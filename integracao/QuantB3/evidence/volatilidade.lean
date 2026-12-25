-- QuantB3 / IR SHA-256 859e741ebee723a82dd7cb9a3c4e4bc7fb5ea42b9af99c092ce65f77691b1d05
-- Modelo de sinais e alvos. O simulador de ordens em Python está fora da prova.
import QuantB3
open QuantB3

namespace Generated

def filterRule : Rule := (.both (.cmp .gt .profit (.lit .brl (0) 1)) (.cmp .lt (.volatility 10) (.lit .ratio (1) 20)))
def ranking : Signal .ratio := (.volatility 20)

theorem filter_ok : CausalRule filterRule := rule_causal filterRule
theorem ranking_ok : CausalSignal ranking := signal_causal ranking
theorem filings_ok : StableFilings filterRule := rule_stable_filings filterRule
theorem filings_rank_ok : StableSignalFilings ranking := signal_stable_filings ranking
theorem filings_basket_ok : StableBasketFilings filterRule ranking false 3 4000 :=
  basket_stable_filings filterRule ranking false 3 4000
theorem index_equivalence_ok : IndexEquivalent filterRule ranking false 3 4000 :=
  indexed_basket_eq filterRule ranking false 3 4000
theorem portfolio_ok : CausalBasket filterRule ranking false 3 4000 :=
  basket_causal filterRule ranking false 3 4000
theorem allocation_ok (xs : List String) (m : Market) (t : Nat) :
    SafeWeights 4000 (basket filterRule ranking false 3 4000 xs m t) :=
  basket_safe filterRule ranking false 3 4000 xs m t
theorem size_ok (xs : List String) (m : Market) (t : Nat) :
    (basket filterRule ranking false 3 4000 xs m t).length ≤ 3 :=
  basket_size filterRule ranking false 3 4000 xs m t
theorem cash_ok : MaxAffordable 2 100 :=
  affordable_correct 2 100 (by decide)
theorem weights_ok (n : Nat) :
    targetBps 4000 n ≤ 4000 ∧ n * targetBps 4000 n ≤ 10000 :=
  weights_safe 4000 n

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
