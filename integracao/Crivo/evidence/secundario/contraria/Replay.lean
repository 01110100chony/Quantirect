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
    (warm : 200 ≤ t) : (t - p.lag) + 2 ≤ t := by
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
namespace Crivo

/-- Em centavos. 'inflow' já desconta a tarifa de venda. -/
structure Transfer where
  outflow : Nat
  inflow : Nat
  fee : Nat
  spread : Nat
  deriving Inhabited

def ceilDiv (a b : Nat) := (a+b-1) / b

def trade (old next ask bid cost : Nat) : Transfer :=
  let buy := old < next
  let gross := if buy then ceilDiv ((next-old)*ask) 100 else (old-next)*bid/100
  let fee := ceilDiv (gross*cost) 10000
  if buy then ⟨gross+fee, 0, fee, ceilDiv ((next-old)*(ask-bid)) 100⟩
  else ⟨0, gross-fee, fee, 0⟩

def balance (cash : Nat) (x : Transfer) := cash + x.inflow - x.outflow

theorem conservation (cash : Nat) (x : Transfer) (h : x.outflow ≤ cash+x.inflow) :
    balance cash x + x.outflow = cash + x.inflow := by
  unfold balance
  omega

def closeLedger : Nat → List Transfer → Option Nat
  | c, [] => some c
  | c, x::xs => if x.outflow ≤ c+x.inflow then closeLedger (balance c x) xs else none

theorem ledgerConservation (xs : List Transfer) (c d : Nat)
    (h : closeLedger c xs = some d) :
    d + (xs.map Transfer.outflow).sum = c + (xs.map Transfer.inflow).sum := by
  induction xs generalizing c with
  | nil => simp [closeLedger] at h; simp [h]
  | cons x xs ih =>
    simp only [closeLedger] at h
    split at h
    · rename_i ok
      have hb := conservation c x ok
      have recEq := ih (balance c x) h
      simp only [List.map_cons, List.sum_cons]
      omega
    · contradiction

structure Budget where
  cash : Nat
  held : Nat
  ask : Nat
  bid : Nat
  target : Nat
  cap : Nat
  fee : Nat

def Budget.upper (b : Budget) : Nat :=
  (b.cash + b.held*b.bid/100) * b.target / (100*b.ask)

def Budget.fits (b : Budget) (n : Nat) : Bool :=
  let x := trade b.held n b.ask b.bid b.fee
  let pos := n*b.bid/100
  decide (x.outflow ≤ b.cash+x.inflow ∧ pos*10000 ≤ b.cap*(pos+balance b.cash x))

-- A especificação enumera só a cauda acima do lote declarado. Não reutiliza
-- a busca binária do motor e não pressupõe monotonicidade dos arredondamentos.
def exactLot (b : Budget) (q : Nat) : Bool :=
  decide (q ≤ b.upper) && b.fits q &&
  (List.range' (q+1) (b.upper-q)).all (fun n => !(b.fits n))

theorem maximalLot (b : Budget) (q : Nat) (h : exactLot b q = true) :
    q ≤ b.upper ∧ b.fits q = true ∧
    ∀ n, n ≤ b.upper → b.fits n = true → n ≤ q := by
  simp only [exactLot, Bool.and_eq_true, decide_eq_true_eq, List.all_eq_true] at h
  refine ⟨h.1.1, h.1.2, ?_⟩
  intro n h1 h2
  apply Nat.le_of_not_lt
  intro hn
  have mem : n ∈ List.range' (q+1) (b.upper-q) := by
    apply List.mem_range'.mpr
    refine ⟨n-q-1, by omega, ?_⟩
    simp only [Nat.one_mul]
    omega
  have bad := h.2 n mem
  simp [h2] at bad

theorem uniqueLot (b : Budget) (x y : Nat)
    (hx : exactLot b x = true) (hy : exactLot b y = true) : x = y := by
  obtain ⟨a,bx,c⟩ := maximalLot b x hx
  obtain ⟨d,by',f⟩ := maximalLot b y hy
  exact Nat.le_antisymm (f x a bx) (c y d by')

def accrued (cash : Nat) (rates : Array Nat) :=
  rates.foldl (fun c j => c + (c*j + 50000000) / 100000000) cash

theorem noFuture (known : Nat → Nat) (lo hi t : Nat)
    (ok : (List.range' lo (hi+1-lo)).all (fun j => decide (known j < t)) = true) :
    ∀ j, lo ≤ j → j ≤ hi → known j < t := by
  intro j a b
  have mem : j ∈ List.range' lo (hi+1-lo) := by
    apply List.mem_range'.mpr
    refine ⟨j-lo, by omega, ?_⟩
    simp only [Nat.one_mul]
    omega
  exact of_decide_eq_true (List.all_eq_true.mp ok j mem)

end Crivo

#print axioms Crivo.conservation
#print axioms Crivo.ledgerConservation
#print axioms Crivo.maximalLot
#print axioms Crivo.uniqueLot
#print axioms Crivo.noFuture

namespace Crivo
theorem financedLot (b : Budget) (q : Nat) (ok : exactLot b q = true) :
    let x := trade b.held q b.ask b.bid b.fee
    let pos := q*b.bid/100
    balance b.cash x + x.outflow = b.cash + x.inflow ∧
    pos*10000 ≤ b.cap*(pos+balance b.cash x) := by
  have h := (maximalLot b q ok).2.1
  simp only [Budget.fits, decide_eq_true_eq] at h
  exact ⟨conservation _ _ h.1, h.2⟩

theorem finalCash (xs : List Transfer) (d : Nat)
    (h : closeLedger 10000000 xs = some d) :
    d + (xs.map Transfer.outflow).sum = 10000000 + (xs.map Transfer.inflow).sum :=
  ledgerConservation xs _ d h
end Crivo
#print axioms Crivo.financedLot
#print axioms Crivo.finalCash
open Crivo
def useTape : Bool := false
def selected : Policy := ⟨[.rise 42 65, .above 126], true, 3500, 4500, 10, 3, 3⟩
theorem selectedValid : wellFormed selected = true := by decide
theorem selectedBound (x : Nat → Nat) (t : Nat) :
    signal selected x t ≤ selected.cap ∧ selected.cap ≤ 8000 :=
  bounded selected x t selectedValid
#print axioms selectedValid
#print axioms selectedBound

structure Quote where
  mat : Nat
  rate : Nat
  ask : Nat
  bid : Nat
  deriving Inhabited

structure Slice where
  day : Nat
  known : Nat
  bit : Nat
  interest : Array Nat
  quotes : Array Quote
  deriving Inhabited

def checkRow (ok : Bool) (name : String) : IO Unit := do
  unless ok do throw (IO.userError s!"mismatch {name}")

def numbers (s : String) : IO (Array Nat) := do
  let mut a := #[]
  for value in s.trim.splitOn " " do
    let some n := value.toNat? | throw (IO.userError "invalid number")
    a := a.push n
  return a

def marketRow (s : String) : IO Slice := do
  let a ← numbers s
  checkRow (a.size ≥ 8 && a[2]! ≤ 1 && (useTape || a[2]! == 0)) "market"
  let k := a[3]! + 4
  checkRow (a.size ≥ k+4 && (a.size-k)%4 == 0 && a[1]! ≥ a[0]!) "format"
  let mut book := #[]
  let mut prev := a[0]!
  for i in [k:a.size:4] do
    let q : Quote := ⟨a[i]!, a[i+1]!, a[i+2]!, a[i+3]!⟩
    checkRow (q.mat > prev && q.ask ≥ q.bid && q.bid > 0 && q.rate > 0) "quotes"
    prev := q.mat
    book := book.push q
  return ⟨a[0]!,a[1]!,a[2]!,a.extract 4 k,book⟩

def findPrice (x : Slice) (v : Nat) : IO Quote := do
  let some q := x.quotes.find? (fun q => q.mat == v) | throw (IO.userError s!"no quote {v}")
  return q

structure Wallet where
  cash : Nat
  units : Nat
  mat : Nat

def fill (x : Slice) (q : Quote) (w : Wallet) (n : Nat)
    (os : Array Nat) : IO (Wallet × Array Nat) := do
  if n == w.units then return (w,os)
  let delta := trade w.units n q.ask q.bid selected.fee
  let some cash := closeLedger w.cash [delta] | throw (IO.userError "negative cash")
  let buy := n > w.units
  let log := #[x.day, q.mat, if buy then 1 else 0,
               if buy then n-w.units else w.units-n, if buy then q.ask else q.bid,
               delta.outflow,delta.inflow,delta.fee,delta.spread,cash]
  return (⟨cash,n,if n == 0 then 0 else q.mat⟩,os ++ log)

def main (args : List String) : IO Unit := do
  let [path] := args | throw (IO.userError "witness path")
  let lines := ((← IO.FS.readFile path).trim.splitOn "\n").toArray
  let h ← numbers lines[0]!
  checkRow (h.size == 2) "header"
  let start := h[0]!
  let size := h[1]!
  checkRow (start ≥ 200 && size > start+1 && lines.size == 1+size+(size-start)) "calendar"
  let mut market : Array Slice := #[]
  let mut prev := 0
  for i in [0:size] do
    let d ← marketRow lines[i+1]!
    checkRow (d.day > prev) "dates"
    prev := d.day
    market := market.push d
  let known := fun j => market[j]!.known
  let rates := fun j => market[j]!.quotes.back!.rate
  let source := fun j => if useTape then market[j]!.bit else rates j
  let mut w : Wallet := ⟨10000000, 0, 0⟩
  let mut bench := w.cash
  let mut count := 0
  let mut flows : Array Transfer := #[]
  let mut fills := 0
  for i in [start:size] do
    let x := market[i]!
    let row ← numbers lines[1+size+(i-start)]!
    checkRow (row.size ≥ 9) "day"
    if i > start then
      let capital := accrued w.cash x.interest
      flows := flows.push ⟨0,capital-w.cash,0,0⟩
      w := {w with cash := capital}
      bench := accrued bench x.interest
    let last := i+1 == size
    let decideNow := (i-start) % selected.period == 0 || last
    let t := i - selected.lag
    let title := market[t]!.quotes.back!.mat
    let target := if last then 0 else signal selected source i
    let mut os := #[]
    if decideNow then
      checkRow ((List.range' 0 (t+1)).all (fun j => decide (known j < x.day))) s!"knowledge {x.day}"
      count := count+1
      if w.units > 0 && (target == 0 || title != w.mat) then
        let f ← fill x (← findPrice x w.mat) w 0 os
        w := f.1
        os := f.2
      if target > 0 then
        let q ← findPrice x title
        let b : Budget := ⟨w.cash,w.units,q.ask,q.bid,target,selected.cap,selected.fee⟩
        let n := row[6]!
        checkRow (exactLot b n) s!"lot {x.day}"
        let f ← fill x q w n os
        w := f.1
        os := f.2
    let mut pos := 0
    if w.units > 0 then
      let q ← findPrice x w.mat
      pos := w.units*q.bid/100
    let nav := pos+w.cash
    let mut expected := #[x.day,nav,bench,w.cash,pos,w.mat,w.units,
                          if pos*10000 > selected.cap*nav then 1 else 0, if decideNow then 1 else 0]
    if decideNow then
      checkRow (accepts selected pos nav) "cap"
      expected := expected ++ #[i,market[t]!.day,rates t,target,title,pos,nav,if last then 1 else 0]
    for j in [0:os.size:10] do
      flows := flows.push ⟨os[j+5]!,os[j+6]!,os[j+7]!,os[j+8]!⟩
    fills := fills+os.size/10
    checkRow (row == expected ++ os) s!"ledger {x.day}"
  checkRow (w.units == 0 && w.mat == 0) "terminal"
  checkRow (closeLedger 10000000 flows.toList == some w.cash) "cash conservation"
  IO.println s!"CRIVO_OK {count} {size-start} {fills} {w.cash}"
