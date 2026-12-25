-- QuantB3 / IR SHA-256 0376f195a698ff78209158b885b8dc0632910de9c4e775159da1f1aed734a369
-- Modelo de sinais e alvos. O simulador de ordens em Python está fora da prova.
import QuantB3
open QuantB3

namespace Generated

def filterRule : Rule := (.both (.both (.cmp .gt .profit (.lit .brl (0) 1)) (.cmp .ge .roe (.lit .ratio (2) 25))) (.cmp .ge .close (.sma 10)))
def ranking : Signal .ratio := (.lag .roe 1)

theorem filter_ok : CausalRule filterRule := rule_causal filterRule
theorem ranking_ok : CausalSignal ranking := signal_causal ranking
theorem filings_ok : StableFilings filterRule := rule_stable_filings filterRule
theorem filings_rank_ok : StableSignalFilings ranking := signal_stable_filings ranking
theorem filings_basket_ok : StableBasketFilings filterRule ranking true 4 3000 :=
  basket_stable_filings filterRule ranking true 4 3000
theorem index_equivalence_ok : IndexEquivalent filterRule ranking true 4 3000 :=
  indexed_basket_eq filterRule ranking true 4 3000
theorem portfolio_ok : CausalBasket filterRule ranking true 4 3000 :=
  basket_causal filterRule ranking true 4 3000
theorem allocation_ok (xs : List String) (m : Market) (t : Nat) :
    SafeWeights 3000 (basket filterRule ranking true 4 3000 xs m t) :=
  basket_safe filterRule ranking true 4 3000 xs m t
theorem size_ok (xs : List String) (m : Market) (t : Nat) :
    (basket filterRule ranking true 4 3000 xs m t).length ≤ 4 :=
  basket_size filterRule ranking true 4 3000 xs m t
theorem cash_ok : MaxAffordable 3 100 :=
  affordable_correct 3 100 (by decide)
theorem weights_ok (n : Nat) :
    targetBps 3000 n ≤ 3000 ∧ n * targetBps 3000 n ≤ 10000 :=
  weights_safe 3000 n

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
