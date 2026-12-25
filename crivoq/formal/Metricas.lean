import Std
import Std.Internal.Rat
/-!
Revisão das 15 métricas do perfil QuantB3. Dois arquivos distintos.
Os valores publicados ficam fora do cálculo dos resultados esperados.
-/
namespace Metricas

open Std.Internal

def scale : Nat := 1000000000000000000
def tolerance : Nat := 1000000000000

/- Busca com testemunha de raiz inteira, a partir do método do módulo
   QuantB3.formal. A escala de saída da métrica é independente da DSL. -/
private def bisect (n lo hi : Nat) (a : lo*lo ≤ n) (b : n < hi*hi) (c : lo < hi) :
    {r : Nat // r*r ≤ n ∧ n < (r+1)*(r+1)} :=
  if h : hi = lo+1 then ⟨lo, a, by rw [← h]; exact b⟩
  else
    let m := (lo+hi)/2
    if z : m*m ≤ n then bisect n m hi z b (by omega)
    else bisect n lo m a (Nat.lt_of_not_ge z) (by omega)
termination_by hi - lo
decreasing_by all_goals omega

def root (n : Nat) : {r : Nat // r*r ≤ n ∧ n < (r+1)*(r+1)} :=
  bisect n 0 (n+1) (by simp)
    (Nat.lt_of_lt_of_le (Nat.lt_succ_self n) (Nat.le_mul_of_pos_left _ (Nat.succ_pos _)))
    (Nat.succ_pos n)

def scaledRoot (num den : Nat) := (root (num * scale * scale / den)).val

/-- A raiz da razão não negativa fica entre k/S e (k+1)/S. -/
theorem root_interval (num den : Nat) (h : 0 < den) :
    let k := scaledRoot num den
    k*k*den ≤ num*scale*scale ∧ num*scale*scale < (k+1)*(k+1)*den := by
  have p := (root (num * scale * scale / den)).property
  exact ⟨(Nat.le_div_iff_mul_le h).mp p.1, (Nat.div_lt_iff_lt_mul h).mp p.2⟩

def matchRatio (n : Int) (d : Nat) (a : Int) (b : Nat) : Bool :=
  let x := n * (b:Int)
  let y := a * (d:Int)
  decide ((x-y).natAbs * tolerance ≤ max (d*b) (max x.natAbs y.natAbs))

theorem exact_ratio (n : Int) (d b : Nat) :
    matchRatio n d (n * (b:Int)) (d*b) = true := by
  simp [matchRatio, Int.mul_assoc, Int.mul_comm (d:Int)]

/-- Dentro do intervalo unitário, a comparação exige erro absoluto ≤ 10⁻¹². -/
theorem unit_error (n a : Int) (d b : Nat)
    (hn : n.natAbs ≤ d) (ha : a.natAbs ≤ b)
    (h : matchRatio n d a b = true) :
    (n * (b:Int) - a * (d:Int)).natAbs * tolerance ≤ d*b := by
  unfold matchRatio at h
  apply Nat.le_trans (of_decide_eq_true h)
  apply Nat.max_le.mpr
  constructor
  · exact Nat.le_refl _
  apply Nat.max_le.mpr
  constructor
  · simpa [Int.natAbs_mul] using Nat.mul_le_mul_right b hn
  · simpa [Int.natAbs_mul, Nat.mul_comm b] using Nat.mul_le_mul_right d ha

#print axioms root_interval
#print axioms exact_ratio
#print axioms unit_error

def check (ok : Bool) (why : String) : IO Unit := do
  unless ok do throw (IO.userError why)

def cells (rows : Array String) (i : Nat) : IO (List String) := do
  let some line := rows[i]? | throw (IO.userError "linha ausente")
  return line.trim.splitOn ","

def nums (rows : Array String) (i : Nat) : IO (List Nat) := do
  (← cells rows i).mapM fun v => do
    let some x := v.toNat? | throw (IO.userError "natural esperado")
    return x

-- Para uma volatilidade sem amostra, o denominador zero é o marcador de ausência.
def compare (report : Array String) (i : Nat) (key : String) (n : Int) (d : Nat := 1)
    (integer : Bool := true) : IO Unit := do
  let [name,num,den] ← cells report i | throw (IO.userError key)
  let some a := num.toInt? | throw (IO.userError key)
  let some b := den.toNat? | throw (IO.userError key)
  let valid := if integer || d == 0 then n == a && b == d
               else b > 0 && matchRatio n d a b
  let sign := key != "volatility_annualized" || a ≥ 0
  check (key == name && valid && sign) s!"{key} esperado {n}/{d}, recebido {a}/{b}"
  IO.println s!"M,{key},{n},{d}"

structure Accounts where
  last : Nat
  total : Nat
  drop : Nat
  peak : Nat
  stale : Nat
  variance : Option Rat

def returns (rows : Array String) (start days : Nat) : IO Accounts := do
  let mut prev : Nat := 0
  let mut peak := start
  let mut total := 0
  let mut draw := 0
  let mut atPeak := start
  let mut stale := 0
  let mut sum : Rat := 0
  let mut squares : Rat := 0
  let mut count := 0
  for j in [:days] do
    let [nav,old] ← nums rows (j+1) | throw (IO.userError "saldo")
    if old > 0 then stale := stale + 1
    peak := max peak nav
    if (peak - nav) * atPeak > draw * peak then
      draw := peak - nav
      atPeak := peak
    total := total + nav
    if j > 0 && prev > 0 then
      let v := mkRat ((nav : Int) - prev) prev
      sum := sum + v
      squares := squares + v*v
      count := count + 1
    prev := nav
  check (total > 0) "turnover sem denominador"
  if count + 1 != days || count < 2 then
    return ⟨prev,total,draw,atPeak,stale,none⟩
  let variance := (mkRat count 1 * squares - sum * sum) * mkRat 252 (count * (count - 1))
  check (variance.num ≥ 0 && variance.den > 0) "variancia invalida"
  return ⟨prev,total,draw,atPeak,stale,some variance⟩

def trades (rows : Array String) (first count rate : Nat) : IO (Nat × Nat × Nat) := do
  let mut total := 0
  let mut fees := 0
  let mut slip := 0
  for j in [:count] do
    let [qty,price,opening] ← nums rows (first+j) | throw (IO.userError "negocio")
    let gross := qty * price
    total := total + gross
    fees := fees + (gross * rate + 5000) / 10000
    slip := slip + qty * (max price opening - min price opening)
  return (total,fees,slip)

def events (rows : Array String) (first count : Nat) : IO (Nat × Nat × Nat) := do
  let mut rights := 0
  let mut paid := 0
  let mut proceeds := 0
  for j in [:count] do
    let [ex,inflow,sale] ← nums rows (first+j) | throw (IO.userError "evento")
    rights := rights + ex
    paid := paid + inflow
    check (paid ≤ rights) "pagamento sem direito"
    proceeds := proceeds + sale
  return (rights,paid,proceeds)

def review (rows report : Array String) : IO Unit := do
  let [start,rate,days,nTrades,nEvents,nOrders] ← nums rows 0 | throw (IO.userError "cabecalho")
  check (start > 0 && days > 0 && rate ≤ 500 && rows.size == 1 + days + nTrades + nEvents + nOrders
         && report.size == 15) "tamanho ou parametros invalidos"
  let book ← returns rows start days
  let (gross,fees,slip) ← trades rows (1+days) nTrades rate
  let (rights,paid,proceeds) ← events rows (1+days+nTrades) nEvents
  let mut pending := 0
  for i in [:nOrders] do
    let [status] ← cells rows (1+days+nTrades+nEvents+i) | throw (IO.userError "ordem")
    if status == "PENDING_END" then pending := pending + 1
  compare report 0 "initial_equity_cents" start
  compare report 1 "final_equity_cents" book.last
  compare report 2 "total_return" ((book.last:Int) - start) start false
  compare report 3 "max_drawdown" (-(book.drop:Int)) book.peak false
  match book.variance with
  | none => compare report 4 "volatility_annualized" 0 0 false
  | some x => compare report 4 "volatility_annualized" (scaledRoot x.num.toNat x.den) scale false
  compare report 5 "turnover" (gross * days : Nat) book.total false
  compare report 6 "fees_cents" fees
  compare report 7 "slippage_cents" slip
  compare report 8 "dividends_cents" rights
  compare report 9 "dividends_paid_cents" paid
  compare report 10 "receivables_cents" (rights-paid : Nat)
  compare report 11 "delist_proceeds_cents" proceeds
  compare report 12 "trade_count" nTrades
  compare report 13 "pending_order_count" pending
  compare report 14 "stale_days" book.stale

end Metricas

def main (args : List String) : IO Unit := do
  let [inputs,report] := args | throw (IO.userError "informe trilha e metricas")
  Metricas.review (← IO.FS.lines inputs) (← IO.FS.lines report)
