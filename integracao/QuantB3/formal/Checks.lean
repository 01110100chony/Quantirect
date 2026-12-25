import QuantB3

/-! Kernel-checked examples for the concrete DSL semantics. -/
open QuantB3
namespace Checks

def filterRule : Rule :=
  .both (.cmp .ge (.liquidity 5) (.lit .brl 1000000 1))
        (.cmp .gt (.momentum 5) (.lit .ratio 0 1))

def ranking : Signal .ratio := .momentum 5

theorem filter_ok : CausalRule filterRule := rule_causal filterRule
theorem ranking_ok : CausalSignal ranking := signal_causal ranking
theorem weights_ok (n : Nat) :
    targetBps 3500 n ≤ 3500 ∧ n * targetBps 3500 n ≤ 10000 :=
  weights_safe 3500 n

def sample : History
  | 0 => { close := some 100, volume := some 300 }
  | 1 => { close := some 55, volume := some 600, splitNum := 2 }
  | 2 => { close := some 54, volume := some 900, profit := some 100 }
  | _ => {}

/- The split is after the first close but before the second.
100 becomes 50, so 55/50 - 1 = 1/10 and the mean is 105/2. -/
example : evalRule (.cmp .eq (.momentum 1) (.lit .ratio 1 10)) sample 1 = some true := by decide
example : evalRule (.cmp .eq (.sma 2) (.lit .price 105 2)) sample 1 = some true := by decide
example : evalRule (.cmp .eq (.liquidity 3) (.lit .brl 600 1)) sample 2 = some true := by decide
example : evalRule (.cmp .eq (.lag .close 1) (.lit .price 100 1)) sample 1 = some true := by decide
example : evalRule (.cmp .gt .profit (.lit .brl (-1) 1)) sample 2 = some true := by decide
example : evalRule (.cmp .lt (.momentum 1) (.lit .ratio 0 1)) sample 2 = some true := by decide
example : evalRule (.neg (.cmp .ne .close (.lit .price 54 1))) sample 2 = some true := by decide

/- Incomplete windows, insufficient history and missing fundamentals stay missing. -/
example : evalSignal (.sma 3) sample 1 = none := by decide
example : evalSignal (.lag .close 2) sample 1 = none := by decide
example : evalRule (.either (.truth true) (.cmp .le .roe (.lit .ratio 2 5))) sample 2 = none := by decide
example : evalRule (.both (.truth false) (.cmp .ge .profit (.lit .brl 1 1))) sample 1 = none := by decide
example : evalRule (.neg (.cmp .ge .profit (.lit .brl 1 1))) sample 1 = none := by decide
example : evalSignal (.lit .brl 100 0) sample 2 = none := by decide

example : targetBps 3500 0 = 0 := by decide
example : targetBps 3500 2 = 3500 := by decide
example : targetBps 3500 3 = 3333 := by decide

/- The untyped comparison below must fail because BRL and ratios differ. -/
example : True := by
  fail_if_success exact (show True from (let _ : Rule := .cmp .gt .close .roe; True.intro))
  exact True.intro

end Checks

namespace Checks

theorem portfolio_ok : CausalBasket filterRule ranking true 3 3500 :=
  basket_causal filterRule ranking true 3 3500

theorem filings_ok : StableFilings filterRule := rule_stable_filings filterRule

theorem allocation_ok (xs : List String) (m : Market) (t : Nat) :
    SafeWeights 3500 (basket filterRule ranking true 3 3500 xs m t) :=
  basket_safe filterRule ranking true 3 3500 xs m t

def exampleMarket : Market := fun sym _ =>
  match sym with
  | "X3" => {close := some 30, profit := some 500}
  | "A3" => {close := some 20, profit := some 500}
  | "B3" => {close := some 20, profit := some 20}
  | "N3" => {profit := some 1000}
  | _ => {close := some 10}

def sampleSymbols := ["X3", "B3", "A3", "C3", "N3", "X3"]

/- Equal scores tie by symbol. Duplicates, missing close and unknown scores are absent. -/
#guard basket (.truth true) .profit true 2 4000 sampleSymbols exampleMarket 0 ==
    [("A3", 4000), ("X3", 4000)]

#guard basket (.truth true) .profit false 3 5000 sampleSymbols exampleMarket 0 ==
    [("B3", 3333), ("A3", 3333), ("X3", 3333)]

#guard basket (.cmp .gt .close (.lit .price 25 1)) .profit true 2 4000 sampleSymbols exampleMarket 0 ==
    [("X3", 4000)]

#guard basket (.truth false) .close true 3 5000 sampleSymbols exampleMarket 0 == []

def reports : List Filing :=
  [{period := 2021, available := 2, profit := some 10},
   {period := 2021, available := 5, profit := some 30},
   {period := 2022, available := 7, profit := some 50},
   {period := 2021, available := 8, profit := some 90}]

def exampleHistory := withFilings sample id reports

example : evalSignal .profit exampleHistory 1 = none := by decide
example : evalSignal .profit exampleHistory 4 = some 10 := by decide
example : evalSignal .profit exampleHistory 5 = some 30 := by decide
example : evalSignal .profit exampleHistory 9 = some 50 := by decide
example : evalSignal (.lag .profit 5) exampleHistory 9 = some 10 := by decide

example : True := by
  fail_if_success exact (show True from (let _ : Rule := .cmp .gt .close .profit; True.intro))
  exact True.intro

end Checks

namespace Checks

theorem cash_ok : MaxAffordable 2 100 := affordable_correct 2 100 (by decide)

example : fee 4999 1 = 0 := by decide
example : fee 5000 1 = 1 := by decide
example : fee 5001 1 = 1 := by decide
example : affordable 5000 50 1 100 = 0 := by decide
example : affordable 5001 50 1 100 = 100 := by decide
example : affordable 10000 50 1 100 = 100 := by decide
example : affordable 10001 50 1 100 = 200 := by decide
example : affordable 5 6 0 1 = 0 := by decide
example : affordable 5 5 0 1 = 1 := by decide

end Checks

namespace Checks

/- A 2:1 split followed by an unchanged adjusted price has zero volatility.
With +10% and -10%, population standard deviation is exactly 10%. -/
def steady : History
  | 0 => {close := some 100}
  | 1 => {close := some 50, splitNum := 2}
  | _ => {close := some 50}

def swings : History
  | 0 => {close := some 100}
  | 1 => {close := some 55, splitNum := 2}
  | _ => {close := some (Std.Internal.mkRat 99 2)}

#guard evalSignal (.volatility 2) steady 2 == some 0
#guard evalSignal (.volatility 2) swings 2 == some (Std.Internal.mkRat 1 10)
#guard evalSignal (.volatility 2) swings 1 == none
#guard evalSignal (.volatility 2) sample 3 == none
#guard evalSignal (.lag (.volatility 2) 1) swings 3 == some (Std.Internal.mkRat 1 10)
#guard evalSignal (.volatility 2) sample 2 == some (Std.Internal.mkRat 59090 1000000)
#guard natSqrt 999999999999 == 999999
#guard natSqrt 1000000000000 == 1000000

/- Every clock tick is a microsecond. Same period, newer version, then older
fiscal period restated. Rows may arrive in any order. -/
def updates : List Filing :=
  [{period := 3, available := 20, profit := some 1, sourceKey := "v1"},
   {period := 2, available := 22, profit := some 8, sourceKey := "late"},
   {period := 3, available := 21, roe := some 0, sourceKey := "v2"}]

#guard ((asOf updates 20).map Filing.sourceKey) == some "v1"
#guard ((asOf updates 21).map Filing.sourceKey) == some "v2"
#guard ((asOf updates 22).map Filing.sourceKey) == some "v2"
#guard ((asOf updates 22).bind Filing.profit) == none

theorem filings_rank_ok : StableSignalFilings (.lag .roe 1) :=
  signal_stable_filings _
theorem filings_basket_ok : StableBasketFilings filterRule ranking true 3 3500 :=
  basket_stable_filings _ _ _ _ _

end Checks

namespace Checks

theorem index_equivalence_ok : IndexEquivalent filterRule ranking true 3 3500 :=
  indexed_basket_eq _ _ _ _ _

#guard ((indexedAsOf reports 1).map Filing.profit) == none
#guard ((indexedAsOf reports 2).bind Filing.profit) == some 10
#guard ((indexedAsOf reports 5).bind Filing.profit) == some 30
#guard ((indexedAsOf reports 8).bind Filing.profit) == some 50
#guard ((indexedAsOf reports 8).map Filing.period) == some 2022
end Checks
