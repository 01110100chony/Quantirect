import Std
import Std.Internal.Rat

/-!
A small, executable specification, indexed by trading session, for one symbol.
No data access or system clock is available inside the expression language.
The observation at index t is an as-of snapshot, not a restated history.
-/

namespace QuantB3

/-- Lean 4.19's exact rationals from its standard library. -/
abbrev Q := Std.Internal.Rat

/-- A market observation for one symbol. Prices, traded value and profit
are in BRL. ROE is a fraction. A 2-for-1 split has splitNum=2, splitDen=1.
The default empty bar carries no data and no corporate action. -/
structure Bar where
  close : Option Q := none
  volume : Option Q := none
  profit : Option Q := none
  roe : Option Q := none
  splitNum : Nat := 1
  splitDen : Nat := 1

abbrev History := Nat → Bar

/-- Histories agree on all information up to and including the decision close. -/
def AgreeThrough (h g : History) (t : Nat) : Prop :=
  ∀ i, i ≤ t → h i = g i

/-- A bounded, backwards-indexed view. Index 0 is the decision close.
Lagging past the first session returns missing, never the first bar. -/
def past (h : History) (t k : Nat) : Option Bar :=
  if k ≤ t then some (h (t - k)) else none

theorem past_agree {h g : History} {t : Nat} (a : AgreeThrough h g t) :
    past h t = past g t := by
  funext k
  unfold past
  rw [a (t-k) (Nat.sub_le t k)]

/-- Adjust only by splits strictly after the historical close and up through t.
An invalid split ratio makes the observation unavailable. -/
def adjustedClose (p : Nat → Option Bar) (k : Nat) : Option Q := do
  let price ← (← p k).close
  let factors ← (List.range k).mapM fun i => do
    let event ← p i
    if event.splitNum = 0 ∨ event.splitDen = 0 then none
    else some (Std.Internal.mkRat event.splitDen event.splitNum)
  return factors.foldl (· * ·) price

/-- Strict rolling mean. Missing inputs never get replaced by zeros. -/
def mean (n : Nat) (read : Nat → Option Q) : Option Q := do
  if n = 0 then none
  else
    let values ← (List.range n).mapM read
    return values.foldl (· + ·) 0 / Std.Internal.mkRat n 1

def momentumAt (p : Nat → Option Bar) (n : Nat) : Option Q := do
  if n = 0 then none
  else
    let previous ← adjustedClose p n
    let current ← adjustedClose p 0
    if previous ≤ 0 then none
    else some (current / previous - 1)

/-- Exact integer square root by bisection, carrying a proof of the floor. -/
private def sqrtRange (n lo hi : Nat) (a : lo * lo ≤ n) (b : n < hi * hi) (c : lo < hi) :
    {k : Nat // k*k ≤ n ∧ n < (k+1)*(k+1)} :=
  if h : hi = lo+1 then
    ⟨lo, a, by rw [← h]; exact b⟩
  else
    let mid := (lo+hi)/2
    if d : mid*mid ≤ n then
      sqrtRange n mid hi d b (by omega)
    else
      sqrtRange n lo mid a (Nat.lt_of_not_ge d) (by omega)
termination_by hi - lo
decreasing_by all_goals omega

private def rootNat (n : Nat) : {k : Nat // k*k ≤ n ∧ n < (k+1)*(k+1)} :=
  sqrtRange n 0 (n+1) (by simp)
    (Nat.lt_of_lt_of_le (Nat.lt_succ_self n) (Nat.le_mul_of_pos_left _ (Nat.succ_pos _)))
    (Nat.succ_pos n)

def natSqrt (n : Nat) : Nat := (rootNat n).val

theorem sqrt_correct (n : Nat) :
    natSqrt n * natSqrt n ≤ n ∧ n < (natSqrt n + 1) * (natSqrt n + 1) :=
  (rootNat n).property

/-- One simple daily return adjusted only for the split between those closes. -/
def dailyReturn (p : Nat → Option Bar) (k : Nat) : Option Q := do
  let b ← p k
  let x ← b.close
  let y ← (← p (k + 1)).close
  if y ≤ 0 ∨ b.splitNum = 0 ∨ b.splitDen = 0 then none
  else some (x / y * Std.Internal.mkRat b.splitNum b.splitDen - 1)

/-- Population standard deviation of n daily simple returns, rounded down once
to whole parts per million. Missing any of the n+1 closes invalidates the window. -/
def volatilityAt (p : Nat → Option Bar) (n : Nat) : Option Q := do
  if n = 0 then none
  else
    let xs ← (List.range n).mapM (dailyReturn p)
    let count := Std.Internal.mkRat n 1
    let avg := xs.foldl (· + ·) 0 / count
    let variance := xs.foldl (fun acc x => acc + (x - avg) * (x - avg)) 0 / count
    let square := variance.num.toNat * 1000000000000 / variance.den
    return Std.Internal.mkRat (natSqrt square) 1000000

/-- The type index prevents comparisons between money and ratios. -/
inductive Dim where
  | brl
  | price
  | ratio

inductive Signal : Dim → Type where
  | close : Signal .price
  | profit : Signal .brl
  | roe : Signal .ratio
  | sma (n : Nat) : Signal .price
  | liquidity (n : Nat) : Signal .brl
  | momentum (n : Nat) : Signal .ratio
  | volatility (n : Nat) : Signal .ratio
  | lag {d : Dim} (s : Signal d) (n : Nat) : Signal d
  | lit (d : Dim) (num : Int) (den : Nat) : Signal d

def evalSignal {d : Dim} (s : Signal d) (h : History) (t : Nat) : Option Q :=
  match s with
  | .close => (h t).close
  | .profit => (h t).profit
  | .roe => (h t).roe
  | .sma n => mean n (adjustedClose (past h t))
  | .liquidity n => mean n (fun k => (past h t k).bind Bar.volume)
  | .momentum n => momentumAt (past h t) n
  | .volatility n => volatilityAt (past h t) n
  | .lag x n => if n ≤ t then evalSignal x h (t-n) else none
  | .lit _ num den => if den = 0 then none else some (Std.Internal.mkRat num den)

inductive Rel where
  | gt | ge | lt | le | eq | ne

def compareQ (op : Rel) (x y : Q) : Bool :=
  match op with
  | .gt => decide (x > y)
  | .ge => decide (x ≥ y)
  | .lt => decide (x < y)
  | .le => decide (x ≤ y)
  | .eq => decide (x ≤ y ∧ y ≤ x)
  | .ne => decide (x < y ∨ y < x)

inductive Rule where
  | truth (b : Bool)
  | cmp {d : Dim} (op : Rel) (lhs rhs : Signal d)
  | both (a b : Rule)
  | either (a b : Rule)
  | neg (p : Rule)

/-- Strict Option semantics even for conjunction and disjunction. -/
def evalRule (p : Rule) (h : History) (t : Nat) : Option Bool :=
  match p with
  | .truth b => some b
  | .cmp op l r => do return compareQ op (← evalSignal l h t) (← evalSignal r h t)
  | .both a b => do
    let u ← evalRule a h t
    let v ← evalRule b h t
    return u && v
  | .either a b => do
    let u ← evalRule a h t
    let v ← evalRule b h t
    return u || v
  | .neg a => do return !(← evalRule a h t)

def CausalSignal {d : Dim} (s : Signal d) : Prop :=
  ∀ (h g : History) (t : Nat), AgreeThrough h g t → evalSignal s h t = evalSignal s g t

def CausalRule (p : Rule) : Prop :=
  ∀ (h g : History) (t : Nat), AgreeThrough h g t → evalRule p h t = evalRule p g t

/-- Structural non-anticipation, including windows, missing observations and lags. -/
theorem signal_causal {d : Dim} (s : Signal d) : CausalSignal s := by
  induction s with
  | close | profit | roe =>
    intro h g t a
    simp only [evalSignal, a t (Nat.le_refl t)]
  | sma n | liquidity n | momentum n | volatility n =>
    intro h g t a
    simp only [evalSignal, past_agree a]
  | lit =>
    intro h g t _
    simp only [evalSignal]
  | lag x n ih =>
    intro h g t a
    have a' : AgreeThrough h g (t - n) :=
      fun i hi => a i (Nat.le_trans hi (Nat.sub_le t n))
    simp only [evalSignal, ih h g (t - n) a']

theorem rule_causal (p : Rule) : CausalRule p := by
  induction p with
  | truth =>
    intro h g t _
    simp only [evalRule]
  | cmp op l r =>
    intro h g t a
    simp only [evalRule, signal_causal l h g t a, signal_causal r h g t a]
  | both u v ihu ihv | either u v ihu ihv =>
    intro h g t a
    simp only [evalRule, ihu h g t a, ihv h g t a]
  | neg u ih =>
    intro h g t a
    simp only [evalRule, ih h g t a]

/-- Per-name target in basis points. Residual budget stays in cash. -/
def targetBps (cap n : Nat) : Nat :=
  if n = 0 then 0 else min cap (10000 / n)

/-- An equal-weight basket of n distinct names respects the per-name cap
and the whole target budget, including when no names qualify. -/
theorem weights_safe (cap n : Nat) :
    targetBps cap n ≤ cap ∧ n * targetBps cap n ≤ 10000 := by
  unfold targetBps
  split
  · simp
  · exact ⟨Nat.min_le_left _ _, Nat.le_trans
      (Nat.mul_le_mul_left n (Nat.min_le_right cap (10000 / n)))
      (Nat.mul_div_le 10000 n)⟩

/-! ## Cross-sectional selection and allocation -/

abbrev Market := String → History

/-- Each current quote must be present. Missing filters or ranking scores
exclude the symbol. All inputs belong to the same session. -/
def candidate {d : Dim} (p : Rule) (r : Signal d) (m : Market) (t : Nat)
    (sym : String) : Option (String × Q) :=
  match (m sym t).close, evalRule p (m sym) t, evalSignal r (m sym) t with
  | some _, some true, some score => some (sym, score)
  | _, _, _ => none

/-- Ties are broken by ascending symbol in both directions. -/
def ranksBefore (descending : Bool) (a b : String × Q) : Bool :=
  if compareQ .eq a.2 b.2 then decide (a.1 ≤ b.1)
  else compareQ (if descending then .gt else .lt) a.2 b.2

def selected {d : Dim} (p : Rule) (r : Signal d) (descending : Bool)
    (top : Nat) (symbols : List String) (m : Market) (t : Nat) : List String :=
  let scored := ((symbols.map (candidate p r m t)).filterMap id).eraseDups
  ((scored.mergeSort (ranksBefore descending)).take top).map Prod.fst

def allocate (cap : Nat) (picks : List String) : List (String × Nat) :=
  picks.map fun name => (name, targetBps cap picks.length)

def basket {d : Dim} (p : Rule) (r : Signal d) (descending : Bool)
    (top cap : Nat) (symbols : List String) (m : Market) (t : Nat) :
    List (String × Nat) :=
  allocate cap (selected p r descending top symbols m t)

/-- Fixed input universe. Only the corresponding histories must agree. -/
def CausalBasket {d : Dim} (p : Rule) (r : Signal d) (descending : Bool)
    (top cap : Nat) : Prop :=
  ∀ (symbols : List String) (m m' : Market) (t : Nat),
    (∀ s ∈ symbols, AgreeThrough (m s) (m' s) t) →
      basket p r descending top cap symbols m t =
      basket p r descending top cap symbols m' t

theorem basket_causal {d : Dim} (p : Rule) (r : Signal d) (descending : Bool)
    (top cap : Nat) : CausalBasket p r descending top cap := by
  intro symbols m m' t ha
  have same : symbols.map (candidate p r m t) = symbols.map (candidate p r m' t) := by
    apply List.map_congr_left
    intro s hs
    have a := ha s hs
    unfold candidate
    rw [a t (Nat.le_refl t), rule_causal p _ _ t a, signal_causal r _ _ t a]
  unfold basket selected
  rw [same]

private theorem sum_equal_weights (xs : List String) (w : Nat) :
    ((xs.map (fun s => (s, w))).map Prod.snd).sum = xs.length * w := by
  induction xs with
  | nil => simp
  | cons x xs ih =>
    simp only [List.map_cons, List.sum_cons, List.length_cons, Nat.succ_mul, ih]
    rw [Nat.add_comm]

def SafeWeights (cap : Nat) (xs : List (String × Nat)) : Prop :=
  (∀ item ∈ xs, item.2 ≤ cap) ∧ (xs.map Prod.snd).sum ≤ 10000

theorem allocate_safe (cap : Nat) (picks : List String) :
    SafeWeights cap (allocate cap picks) := by
  have h := weights_safe cap picks.length
  unfold SafeWeights allocate
  constructor
  · intro item hi
    obtain ⟨_, _, rfl⟩ := List.mem_map.mp hi
    exact h.1
  · rw [sum_equal_weights]
    exact h.2

theorem basket_safe {d : Dim} (p : Rule) (r : Signal d) (descending : Bool)
    (top cap : Nat) (symbols : List String) (m : Market) (t : Nat) :
    SafeWeights cap (basket p r descending top cap symbols m t) :=
  allocate_safe cap _

/-! ## Point-in-time accounting data, one symbol at a time -/

/-- The two timestamp fields may use distinct scales. "period" orders
fiscal ends; "available" and all cutoffs use the same clock. -/
structure Filing where
  period : Nat
  available : Nat
  sourceKey : String := ""
  profit : Option Q := none
  roe : Option Q := none

/-- Prefer the most recent fiscal period. A restatement only supersedes
a filing in the same period. Duplicate keys are rejected by the CSV reader. -/
def latest : List Filing → Option Filing
  | [] => none
  | f :: fs =>
    match latest fs with
    | none => some f
    | some g =>
      if f.period > g.period ∨ (f.period = g.period ∧ f.available > g.available)
      then some f else some g

def asOf (rows : List Filing) (cutoff : Nat) : Option Filing :=
  latest (rows.filter (fun f => decide (f.available ≤ cutoff)))

theorem latest_mem {f : Filing} {xs : List Filing} (found : latest xs = some f) :
    f ∈ xs := by
  induction xs with
  | nil => simp [latest] at found
  | cons x xs ih =>
    simp only [latest] at found
    split at found
    · cases found
      exact List.mem_cons_self
    · next g hg =>
      split at found
      · cases found
        exact List.mem_cons_self
      · cases found
        exact List.mem_cons_of_mem x (ih hg)

/-- A returned filing occurs in the input and was available by the cutoff. -/
theorem asOf_valid {rows : List Filing} {cutoff : Nat} {f : Filing}
    (found : asOf rows cutoff = some f) : f ∈ rows ∧ f.available ≤ cutoff := by
  have h := List.mem_filter.mp (latest_mem found)
  exact ⟨h.1, of_decide_eq_true h.2⟩

theorem asOf_append_future (rows later : List Filing) (cutoff : Nat)
    (future : ∀ f ∈ later, cutoff < f.available) :
    asOf (rows ++ later) cutoff = asOf rows cutoff := by
  have empty : later.filter (fun f => decide (f.available ≤ cutoff)) = [] := by
    apply List.filter_eq_nil_iff.mpr
    intro f hf
    exact fun h => Nat.not_le.mpr (future f hf) (of_decide_eq_true h)
  unfold asOf
  rw [List.filter_append, empty, List.append_nil]

/-- Build complete as-of snapshots. A blank field in a new filing remains blank. -/
def withFilings (h : History) (clock : Nat → Nat) (rows : List Filing) : History :=
  fun t =>
    let f := asOf rows (clock t)
    { h t with profit := f.bind Filing.profit, roe := f.bind Filing.roe }

theorem filings_prefix (h : History) (clock : Nat → Nat)
    (rows later : List Filing) (t : Nat)
    (ordered : ∀ i, i ≤ t → clock i ≤ clock t)
    (future : ∀ f ∈ later, clock t < f.available) :
    AgreeThrough (withFilings h clock (rows ++ later)) (withFilings h clock rows) t := by
  intro i hi
  have a := asOf_append_future rows later (clock i)
    (fun f hf => Nat.lt_of_le_of_lt (ordered i hi) (future f hf))
  unfold withFilings
  rw [a]

def StableFilings (p : Rule) : Prop :=
  ∀ (h : History) (clock : Nat → Nat) (rows later : List Filing) (t : Nat),
    (∀ i, i ≤ t → clock i ≤ clock t) →
    (∀ f ∈ later, clock t < f.available) →
      evalRule p (withFilings h clock (rows ++ later)) t =
      evalRule p (withFilings h clock rows) t

theorem rule_stable_filings (p : Rule) : StableFilings p := by
  intro h clock rows later t ordered future
  exact rule_causal p _ _ t (filings_prefix h clock rows later t ordered future)

private theorem latest_none {xs : List Filing} (h : latest xs = none) : xs = [] := by
  cases xs with
  | nil => rfl
  | cons x xs =>
    simp only [latest] at h
    split at h
    · contradiction
    · split at h <;> contradiction

/-- If any record has arrived, the as-of selector cannot report missing data. -/
theorem asOf_nonempty {rows : List Filing} {cutoff : Nat} {g : Filing}
    (hg : g ∈ rows) (available : g.available ≤ cutoff) :
    ∃ f, asOf rows cutoff = some f := by
  cases h : asOf rows cutoff with
  | some f => exact ⟨f, rfl⟩
  | none =>
    have mem : g ∈ rows.filter (fun f => decide (f.available ≤ cutoff)) :=
      List.mem_filter.mpr ⟨hg, decide_eq_true available⟩
    rw [latest_none h] at mem
    contradiction

/-- Fiscal period has priority over publication time. -/
def NoEarlier (f g : Filing) : Prop :=
  g.period < f.period ∨ (g.period = f.period ∧ g.available ≤ f.available)

private theorem latest_max {xs : List Filing} {f g : Filing}
    (found : latest xs = some f) (hg : g ∈ xs) : NoEarlier f g := by
  induction xs generalizing f with
  | nil => contradiction
  | cons x xs ih =>
    simp only [latest] at found
    split at found
    · next empty =>
      cases found
      rw [latest_none empty] at hg
      simp only [List.mem_singleton] at hg
      subst g
      exact Or.inr ⟨rfl, Nat.le_refl _⟩
    · next y hy =>
      have best : g ∈ xs → NoEarlier y g := by
        intro h
        exact ih hy h
      split at found
      · cases found
        rcases List.mem_cons.mp hg with rfl | tail
        · exact Or.inr ⟨rfl, Nat.le_refl _⟩
        · have better := best tail
          unfold NoEarlier at better ⊢
          omega
      · cases found
        rcases List.mem_cons.mp hg with rfl | tail
        · unfold NoEarlier
          omega
        · exact best tail

/-- No eligible record is more recent than the one emitted by asOf. -/
theorem asOf_maximal {rows : List Filing} {cutoff : Nat} {f g : Filing}
    (found : asOf rows cutoff = some f) (hg : g ∈ rows)
    (available : g.available ≤ cutoff) : NoEarlier f g :=
  latest_max found (List.mem_filter.mpr ⟨hg, decide_eq_true available⟩)

def StableSignalFilings {d : Dim} (s : Signal d) : Prop :=
  ∀ (h : History) (clock : Nat → Nat) (rows later : List Filing) (t : Nat),
    (∀ i, i ≤ t → clock i ≤ clock t) →
    (∀ f ∈ later, clock t < f.available) →
      evalSignal s (withFilings h clock (rows ++ later)) t =
      evalSignal s (withFilings h clock rows) t

theorem signal_stable_filings {d : Dim} (s : Signal d) : StableSignalFilings s := by
  intro h clock rows later t ordered future
  exact signal_causal s _ _ t (filings_prefix h clock rows later t ordered future)

abbrev Documents := String → List Filing

def filingMarket (m : Market) (clock : Nat → Nat) (rows : Documents) : Market :=
  fun sym => withFilings (m sym) clock (rows sym)

/-- Stability is joint across assets, including the selected order and weights. -/
def StableBasketFilings {d : Dim} (p : Rule) (r : Signal d) (descending : Bool)
    (top cap : Nat) : Prop :=
  ∀ (symbols : List String) (m : Market) (clock : Nat → Nat)
    (rows later : Documents) (t : Nat),
    (∀ i, i ≤ t → clock i ≤ clock t) →
    (∀ s ∈ symbols, ∀ f ∈ later s, clock t < f.available) →
    basket p r descending top cap symbols
      (filingMarket m clock (fun s => rows s ++ later s)) t =
    basket p r descending top cap symbols (filingMarket m clock rows) t

theorem basket_stable_filings {d : Dim} (p : Rule) (r : Signal d) (descending : Bool)
    (top cap : Nat) : StableBasketFilings p r descending top cap := by
  intro symbols m clock rows later t ordered future
  apply basket_causal
  intro s hs
  exact filings_prefix (m s) clock (rows s) (later s) t ordered (future s hs)

/-- The number of selected target rows respects the strategy's top limit. -/
theorem basket_size {d : Dim} (p : Rule) (r : Signal d) (descending : Bool)
    (top cap : Nat) (symbols : List String) (m : Market) (t : Nat) :
    (basket p r descending top cap symbols m t).length ≤ top := by
  unfold basket allocate selected
  simp only [List.length_map, List.length_take]
  exact Nat.min_le_left _ _

/-! ## Integer-cent affordability and lot rounding -/

/-- Fee rounded to nearest cent with a half cent rounded up. -/
def fee (notional feeBps : Nat) : Nat :=
  (notional * feeBps + 5000) / 10000

def purchaseCost (qty price feeBps : Nat) : Nat :=
  qty * price + fee (qty * price) feeBps

/-- Whole-share upper bound including half-up rounding. -/
def upperQty (budget price feeBps : Nat) : Nat :=
  (budget * 10000 + 5000 - 1) / (price * (10000 + feeBps))

def affordable (budget price feeBps lot : Nat) : Nat :=
  (upperQty budget price feeBps / lot) * lot

/-- Price includes slippage. Both budget and price are measured in cents.
The floor of the fee contributes exactly 4999 to the inclusive bound. -/
theorem cost_le_iff (budget price feeBps qty : Nat) (hp : 0 < price) :
    purchaseCost qty price feeBps ≤ budget ↔ qty ≤ upperQty budget price feeBps := by
  have pos : 0 < price * (10000 + feeBps) := Nat.mul_pos hp (by omega)
  unfold purchaseCost fee upperQty
  rw [Nat.le_div_iff_mul_le pos, ← Nat.mul_assoc, Nat.mul_add (qty * price)]
  omega

def MaxAffordable (feeBps lot : Nat) : Prop :=
  ∀ (budget price : Nat), 0 < price →
    let qty := affordable budget price feeBps lot
    lot ∣ qty ∧ purchaseCost qty price feeBps ≤ budget ∧
      ∀ q, lot ∣ q → purchaseCost q price feeBps ≤ budget → q ≤ qty

/-- The returned quantity fits, is a lot multiple, and is at least as large
as every other feasible lot multiple. No upper bound on feeBps is needed. -/
theorem affordable_correct (feeBps lot : Nat) (hl : 0 < lot) :
    MaxAffordable feeBps lot := by
  intro budget price hp
  dsimp only [affordable]
  refine ⟨Nat.dvd_mul_left lot _, ?_, ?_⟩
  · exact (cost_le_iff _ _ _ _ hp).mpr (Nat.div_mul_le_self _ _)
  · intro q hq hcost
    obtain ⟨k, rfl⟩ := hq
    have le := (cost_le_iff _ _ _ _ hp).mp hcost
    rw [Nat.mul_comm lot k] at le ⊢
    exact Nat.mul_le_mul_right lot ((Nat.le_div_iff_mul_le hl).mpr le)

/-- Capping a submitted, whole-lot buy order at the affordable quantity
still leaves a whole-lot fill, never exceeding either budget or request. -/
theorem buy_clamped (budget price feeBps lot request : Nat)
    (hp : 0 < price) (hl : 0 < lot) (hr : lot ∣ request) :
    let fill := min request (affordable budget price feeBps lot)
    lot ∣ fill ∧ fill ≤ request ∧ purchaseCost fill price feeBps ≤ budget := by
  have facts := affordable_correct feeBps lot hl budget price hp
  exact ⟨by rw [Nat.min_def]; split; exact hr; exact facts.1,
         Nat.min_le_left _ _,
         (cost_le_iff _ _ _ _ hp).mpr
           (Nat.le_trans (Nat.min_le_right _ _) ((cost_le_iff _ _ _ _ hp).mp facts.2.1))⟩

/-! ## Equivalence of a chronological index and the declarative selector -/

/-- Records in publication order, including ties. -/
def Chronological (rows : List Filing) : Prop :=
  rows.Pairwise (fun x y => x.available ≤ y.available)

/-- Match the admission test of Market.snapshots. Ignore late filings for older
periods. A revision for the same period is admitted even at a tied instant. -/
private def keepRow (previous : Option Filing) (f : Filing) : Bool :=
  match previous with
  | none => true
  | some g => decide (g.period ≤ f.period)

def publicationIndex : Option Filing → List Filing → List Filing
  | _, [] => []
  | previous, f :: fs =>
    if keepRow previous f then f :: publicationIndex (some f) fs
    else publicationIndex previous fs

/-- Rightmost eligible element in the published index. Python searches the
ordered keys by binary search rather than visiting all matching entries. -/
def indexedAsOf (rows : List Filing) (cutoff : Nat) : Option Filing :=
  ((publicationIndex none rows).filter (fun f => decide (f.available ≤ cutoff))).getLast?

private def best : Option Filing → Option Filing → Option Filing
  | none, y => y
  | x, none => x
  | some f, some g =>
    if f.period > g.period ∨ (f.period = g.period ∧ f.available > g.available)
    then some f else some g

private theorem best_assoc (x y z : Option Filing) :
    best x (best y z) = best (best x y) z := by
  cases x with
  | none => simp only [best]
  | some f =>
    cases y with
    | none => simp only [best]
    | some g =>
      cases z with
      | none =>
        have right : ∀ a, best a none = a := by intro a; cases a <;> rfl
        simp only [right]
      | some h =>
        by_cases fg : f.period > g.period ∨ (f.period = g.period ∧ f.available > g.available) <;>
          by_cases gh : g.period > h.period ∨ (g.period = h.period ∧ g.available > h.available) <;>
          simp only [best, fg, gh, ↓reduceIte] <;> repeat' first | rfl | omega | split

private theorem latest_cons (x : Filing) (xs : List Filing) :
    latest (x :: xs) = best (some x) (latest xs) := by
  simp only [latest]
  cases latest xs <;> rfl

private theorem best_eq_keepRow (initial : Option Filing) (x : Filing)
    (prior : ∀ g, initial = some g → g.available ≤ x.available) :
    best initial (some x) = if keepRow initial x then some x else initial := by
  cases initial with
  | none => rfl
  | some g =>
    have h := prior g rfl
    simp only [best, keepRow, decide_eq_true_eq]
    repeat' first | rfl | omega | split

private theorem last_index (initial : Option Filing) (rows : List Filing)
    (ordered : Chronological rows)
    (prior : ∀ f ∈ rows, ∀ g, initial = some g → g.available ≤ f.available) :
    (publicationIndex initial rows).getLast?.or initial = best initial (latest rows) := by
  induction rows generalizing initial with
  | nil => cases initial <;> rfl
  | cons f fs ih =>
    obtain ⟨first, rest⟩ := List.pairwise_cons.mp ordered
    rw [latest_cons, best_assoc, best_eq_keepRow initial f (prior f List.mem_cons_self), publicationIndex]
    split
    · rw [← ih (some f) rest (by
        intro x hx g hg
        cases hg
        exact first x hx), List.getLast?_cons]
      cases (publicationIndex (some f) fs).getLast? <;> rfl
    · exact ih initial rest (fun g hg => prior g (List.mem_cons_of_mem _ hg))

private theorem index_subset {initial : Option Filing} {rows : List Filing} {g : Filing}
    (h : g ∈ publicationIndex initial rows) : g ∈ rows := by
  induction rows generalizing initial with
  | nil => contradiction
  | cons f fs ih =>
    rw [publicationIndex] at h
    split at h
    · rcases List.mem_cons.mp h with rfl | h
      · exact List.mem_cons_self
      · exact List.mem_cons_of_mem _ (ih h)
    · exact List.mem_cons_of_mem _ (ih h)

private theorem index_filter (initial : Option Filing) (rows : List Filing) (t : Nat)
    (ordered : Chronological rows) :
    (publicationIndex initial rows).filter (fun f => decide (f.available ≤ t)) =
    publicationIndex initial (rows.filter (fun f => decide (f.available ≤ t))) := by
  induction rows generalizing initial with
  | nil => rfl
  | cons f fs ih =>
    obtain ⟨first, rest⟩ := List.pairwise_cons.mp ordered
    by_cases ok : f.available ≤ t
    · simp only [List.filter_cons, ok, decide_true, ↓reduceIte, publicationIndex]
      split
      · simp only [List.filter_cons, ok, decide_true, ↓reduceIte, ih _ rest]
      · exact ih initial rest
    · have late : ∀ x ∈ f :: fs, ¬ decide (x.available ≤ t) = true := by
        intro x hx u
        have h := of_decide_eq_true u
        rcases List.mem_cons.mp hx with rfl | right
        · contradiction
        · exact ok (Nat.le_trans (first x right) h)
      rw [List.filter_eq_nil_iff.mpr late, publicationIndex]
      exact List.filter_eq_nil_iff.mpr (fun x hx => late x (index_subset hx))

/-- For every chronological input list and every cutoff, selecting the rightmost
eligible row of the full publication index yields exactly the same record as
filtering the raw rows first and taking their maximum (period, availability).
Equality is of the entire record, including its source and any missing values. -/
theorem indexed_asOf_eq (rows : List Filing) (t : Nat) (ordered : Chronological rows) :
    indexedAsOf rows t = asOf rows t := by
  unfold indexedAsOf asOf
  rw [index_filter _ _ _ ordered]
  have h := last_index none (rows.filter (fun f => decide (f.available ≤ t)))
    (List.Pairwise.filter _ ordered) (by simp)
  rw [best] at h
  simpa using h


/-- Same raw prices and clock as the reference market, with fundamental fields
supplied by a chronological publication index as in the Python evaluator. -/
def indexedMarket (m : Market) (clock : Nat → Nat) (rows : Documents) : Market :=
  fun sym t =>
    let f := indexedAsOf (rows sym) (clock t)
    { m sym t with profit := f.bind Filing.profit, roe := f.bind Filing.roe }

def IndexEquivalent {d : Dim} (p : Rule) (r : Signal d) (descending : Bool)
    (top cap : Nat) : Prop :=
  ∀ (symbols : List String) (m : Market) (clock : Nat → Nat)
    (rows : Documents) (t : Nat),
    (∀ sym ∈ symbols, Chronological (rows sym)) →
    basket p r descending top cap symbols (indexedMarket m clock rows) t =
    basket p r descending top cap symbols (filingMarket m clock rows) t

/-- Replacing the declarative filing lookup with the indexed one preserves the
entire ordered target list for arbitrary filters, lags, ranking and weights. -/
theorem indexed_basket_eq {d : Dim} (p : Rule) (r : Signal d) (descending : Bool)
    (top cap : Nat) : IndexEquivalent p r descending top cap := by
  intro symbols m clock rows t ordered
  apply basket_causal
  intro sym hsym i _
  unfold indexedMarket filingMarket withFilings
  rw [indexed_asOf_eq _ _ (ordered sym hsym)]

end QuantB3
