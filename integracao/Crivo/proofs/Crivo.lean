import Std
/- Crivo 1 | Semântica do sinal e invariantes de autorização. -/
namespace Crivo
inductive Atom where
  | below (window : Nat)
  | above (window : Nat)
  | drop (window amount : Nat)
  | rise (window amount : Nat)
  | floorRate (threshold : Nat)
  | ceilRate (threshold : Nat)

def Atom.valid : Atom → Bool
  | .below n | .above n => decide (1 ≤ n ∧ n ≤ 180)
  | .drop n b | .rise n b => decide (1 ≤ n ∧ n ≤ 180 ∧ b ≤ 9999)
  | .floorRate b | .ceilRate b => decide (b ≤ 9999)

structure Policy where
  rules : List Atom
  useAny : Bool
  weight : Nat
  cap : Nat
  period : Nat
  lag : Nat
  fee : Nat

def wellFormed (p : Policy) : Bool :=
  p.rules.all Atom.valid && decide
    (1 ≤ p.rules.length ∧ p.rules.length ≤ 4 ∧
     0 < p.weight ∧ p.weight ≤ p.cap ∧ p.cap ≤ 8000 ∧
     1 ≤ p.period ∧ p.period ≤ 63 ∧ 2 ≤ p.lag ∧ p.lag ≤ 20 ∧ p.fee ≤ 100)

-- O índice zero da janela é a última observação autorizada.
def Atom.eval (h : Nat → Nat) : Atom → Bool
  | .below n => decide (n * h 0 < ((List.range n).map h).sum)
  | .above n => decide (n * h 0 > ((List.range n).map h).sum)
  | .drop n b => decide (h n ≥ h 0 + b)
  | .rise n b => decide (h 0 ≥ h n + b)
  | .floorRate b => decide (h 0 ≥ b)
  | .ceilRate b => decide (h 0 ≤ b)

def history (source : Nat → Nat) (cutoff : Nat) : Nat → Nat :=
  fun j => source (cutoff - j)

def signal (p : Policy) (source : Nat → Nat) (t : Nat) : Nat :=
  let f := Atom.eval (history source (t - p.lag))
  if (if p.useAny then p.rules.any f else p.rules.all f) then p.weight else 0

theorem causal (p : Policy) (x y : Nat → Nat) (t : Nat)
    (same : ∀ i, i ≤ t - p.lag → x i = y i) :
    signal p x t = signal p y t := by
  have eq : history x (t - p.lag) = history y (t - p.lag) := by
    funext j
    exact same _ (Nat.sub_le _ _)
  unfold signal
  rw [eq]

theorem bounded (p : Policy) (x : Nat → Nat) (t : Nat)
    (valid : wellFormed p = true) : signal p x t ≤ p.cap ∧ p.cap ≤ 8000 := by
  simp only [wellFormed, Bool.and_eq_true, decide_eq_true_eq] at valid
  unfold signal
  dsimp
  split <;> split <;> omega

theorem delayed (p : Policy) (t : Nat) (valid : wellFormed p = true)
    (warm : p.lag ≤ t) : (t - p.lag) + 2 ≤ t := by
  simp only [wellFormed, Bool.and_eq_true, decide_eq_true_eq] at valid
  omega

def accepts (p : Policy) (position nav : Nat) : Bool :=
  decide (nav > 0 ∧ position * 10000 ≤ nav * p.cap)

theorem exposure (p : Policy) (position nav : Nat)
    (valid : wellFormed p = true) (ok : accepts p position nav = true) :
    position * 10000 ≤ nav * 8000 := by
  simp only [wellFormed, Bool.and_eq_true, decide_eq_true_eq] at valid
  simp only [accepts, decide_eq_true_eq] at ok
  exact Nat.le_trans ok.2 (Nat.mul_le_mul_left nav (by omega))

-- Modelo separado de reserva em unidades nominais, com limite fixo.
structure Book where
  filled : Nat
  pending : Nat

inductive Event where
  | reserve (n : Nat)
  | fill (n : Nat)
  | cancel (n : Nat)
  | sell (n : Nat)

def step (limit : Nat) (s : Book) : Event → Book
  | .reserve n => if s.filled + s.pending + n ≤ limit
                  then ⟨s.filled, s.pending + n⟩ else s
  | .fill n => if n ≤ s.pending then ⟨s.filled+n, s.pending-n⟩ else s
  | .cancel n => if n ≤ s.pending then ⟨s.filled, s.pending-n⟩ else s
  | .sell n => if n ≤ s.filled then ⟨s.filled-n, s.pending⟩ else s

def safe (limit : Nat) (s : Book) : Prop := s.filled + s.pending ≤ limit

theorem stepSafe (limit : Nat) (s : Book) (e : Event) (h : safe limit s) :
    safe limit (step limit s e) := by
  unfold safe at *
  cases e <;> simp only [step] <;> split <;> (try simp only) <;> omega

theorem sequenceSafe (limit : Nat) (s : Book) (events : List Event) (h : safe limit s) :
    safe limit (events.foldl (step limit) s) := by
  induction events generalizing s with
  | nil => exact h
  | cons e es ih => exact ih _ (stepSafe limit s e h)

#print axioms causal
#print axioms bounded
#print axioms delayed
#print axioms exposure
#print axioms stepSafe
#print axioms sequenceSafe
end Crivo
