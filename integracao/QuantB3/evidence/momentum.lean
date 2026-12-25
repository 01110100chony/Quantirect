-- QuantB3 / IR SHA-256 6f49562be77a78e5232def07f204581eca3f0ee2b898b8a1416989aa5c65917e
-- Modelo de sinais e alvos. O simulador de ordens em Python está fora da prova.
import QuantB3
open QuantB3

namespace Generated

def filterRule : Rule := (.both (.cmp .ge (.liquidity 5) (.lit .brl (1000000) 1)) (.cmp .gt (.momentum 20) (.lit .ratio (0) 1)))
def ranking : Signal .ratio := (.momentum 20)

theorem filter_ok : CausalRule filterRule := rule_causal filterRule
theorem ranking_ok : CausalSignal ranking := signal_causal ranking
theorem filings_ok : StableFilings filterRule := rule_stable_filings filterRule
theorem filings_rank_ok : StableSignalFilings ranking := signal_stable_filings ranking
theorem filings_basket_ok : StableBasketFilings filterRule ranking true 3 3500 :=
  basket_stable_filings filterRule ranking true 3 3500
theorem index_equivalence_ok : IndexEquivalent filterRule ranking true 3 3500 :=
  indexed_basket_eq filterRule ranking true 3 3500
theorem portfolio_ok : CausalBasket filterRule ranking true 3 3500 :=
  basket_causal filterRule ranking true 3 3500
theorem allocation_ok (xs : List String) (m : Market) (t : Nat) :
    SafeWeights 3500 (basket filterRule ranking true 3 3500 xs m t) :=
  basket_safe filterRule ranking true 3 3500 xs m t
theorem size_ok (xs : List String) (m : Market) (t : Nat) :
    (basket filterRule ranking true 3 3500 xs m t).length ≤ 3 :=
  basket_size filterRule ranking true 3 3500 xs m t
theorem cash_ok : MaxAffordable 2 100 :=
  affordable_correct 2 100 (by decide)
theorem weights_ok (n : Nat) :
    targetBps 3500 n ≤ 3500 ∧ n * targetBps 3500 n ≤ 10000 :=
  weights_safe 3500 n

#print axioms filter_ok
#print axioms ranking_ok
#print axioms filings_ok
#print axioms filings_rank_ok
#print axioms filings_basket_ok
#print axioms index_equivalence_ok
#print axioms portfolio_ok
#print axioms allocation_ok
#print axioms weights_ok
#print axioms size_ok
#print axioms cash_ok
end Generated
