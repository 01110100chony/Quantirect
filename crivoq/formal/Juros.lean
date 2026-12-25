import Std
import Std.Internal.Rat

/- Confere os doze campos publicados do Crivo a partir de movimentos e
   saldos já verificados. Os valores alegados são lidos de outro arquivo. -/
namespace Juros
open Std.Internal

def check (ok : Bool) (why : String) : IO Unit := do
  unless ok do throw (IO.userError why)

def row (a : Array String) (i : Nat) : IO (List Nat) := do
  let some s := a[i]? | throw (IO.userError "linha ausente")
  (s.trim.splitOn ",").mapM fun x => do
    let some k := x.toNat? | throw (IO.userError "natural esperado")
    return k

def claim (a : Array String) (i : Nat) (name : String) : IO (Option Int) := do
  let some s := a[i]? | throw (IO.userError name)
  let [key,value] := s.trim.splitOn "," | throw (IO.userError name)
  check (key == name) name
  if value == "NA" then return none
  let some k := value.toInt? | throw (IO.userError name)
  return some k

def exactField (a : Array String) (i : Nat) (name : String) (v : Nat) : IO Unit := do
  let x ← claim a i name
  check (x == some (v:Int)) name
  IO.println s!"J,{name},1"

def near (k n : Int) (d scale : Nat) : Bool :=
  decide (2 * (k * (d:Int) - n * (scale:Int)).natAbs ≤ d)

theorem exact_scaled (n k : Int) (d s : Nat) (h : k * (d:Int) = n * (s:Int)) :
    near k n d s = true := by simp [near,h]

-- Duas alegações dentro da mesma meia unidade diferem no máximo uma unidade.
theorem half_unit (x y z : Int) (d : Nat)
    (hx : 2 * (x-z).natAbs ≤ d) (hy : 2 * (y-z).natAbs ≤ d) :
    (x-y).natAbs ≤ d := by omega

#print axioms exact_scaled
#print axioms half_unit

def ratio (a : Array String) (i : Nat) (name : String) (n : Int) (d s : Nat) : IO Unit := do
  let some k ← claim a i name | throw (IO.userError name)
  check (d > 0 && near k n d s) name
  IO.println s!"J,{name},{s}"

def sharpe (a : Array String) (n : Nat) (sum sq : Rat) : IO Unit := do
  let name := "sharpe_excesso"
  let x ← claim a 6 name
  let v := mkRat n 1 * sq - sum * sum
  check (v.num ≥ 0) "variancia"
  if n < 2 || v.num == 0 then
    check x.isNone name
    IO.println s!"J,{name},0"
  else
    let some k := x | throw (IO.userError name)
    -- S² = 252*(N-1)*(Σe)² / (N*(N*Σe²-(Σe)²)).
    let m := sum * sum * mkRat (252*(n-1)) n
    let target := 4 * 1000000 * 1000000 * m.num.natAbs * v.den
    let den := m.den * v.num.natAbs
    let lo := 2 * k.natAbs - 1
    let hi := 2 * k.natAbs + 1
    check (k * sum.num ≥ 0 && lo*lo*den ≤ target && target ≤ hi*hi*den) name
    IO.println s!"J,{name},1000000"

def review (a pub : Array String) : IO Unit := do
  let [cap,fee,limit,days,trades,decisions,cdi] ← row a 0 | throw (IO.userError "cabecalho")
  check (cap == 10000000 && limit ≤ 10000 && cdi ≤ 1 && days > 0 && a.size == days + trades + 1
         && pub.size == 12) "parametros"
  let mut last := cap
  let mut ref := cap
  let mut peak := cap
  let mut top := cap
  let mut drop := 0
  let mut drift := 0
  let mut sum : Rat := 0
  let mut sq : Rat := 0
  for j in [:days] do
    let [nav,bench,pos] ← row a (j+1) | throw (IO.userError "dia")
    check (nav > 0 && bench > 0 && pos ≤ nav) "patrimonio"
    if j > 0 then
      let v := mkRat ((nav:Int) * ref - (bench:Int) * last) (last*ref)
      sum := sum + v
      sq := sq + v*v
    peak := max peak nav
    if (peak-nav)*top > drop*peak then
      drop := peak-nav
      top := peak
    if pos*10000 > limit*nav then drift := drift + 1
    last := nav
    ref := bench
  let mut cost := 0
  let mut spread := 0
  for j in [:trades] do
    let [buy,q,ask,bid] ← row a (days+1+j) | throw (IO.userError "negocio")
    check (buy ≤ 1 && q > 0 && ask ≥ bid && bid > 0) "lote ou preco"
    let gross := if buy == 1 then (q*ask+99)/100 else q*bid/100
    cost := cost + (gross*fee+9999)/10000
    if buy == 1 then spread := spread + (q*(ask-bid)+99)/100
  let suffix := if cdi == 1 then "cdi" else "selic"
  exactField pub 0 "final_cent" last
  exactField pub 1 (suffix++"_cent") ref
  ratio pub 2 "retorno" ((last:Int)-cap) cap 1000000000
  ratio pub 3 ("retorno_"++suffix) ((ref:Int)-cap) cap 1000000000
  ratio pub 4 "diferenca_pp" (100*((last:Int)-ref)) cap 10000000
  ratio pub 5 "drawdown" (-(drop:Int)) top 1000000000
  sharpe pub (days-1) sum sq
  exactField pub 7 "ordens" trades
  exactField pub 8 "tarifa_cent" cost
  exactField pub 9 "spread_cent" spread
  exactField pub 10 "dias_deriva" drift
  exactField pub 11 "decisoes" decisions

end Juros

def main (args : List String) : IO Unit := do
  let [input,report] := args | throw (IO.userError "informe trilha e resumo")
  Juros.review (← IO.FS.lines input) (← IO.FS.lines report)
