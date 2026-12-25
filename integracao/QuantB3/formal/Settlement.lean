import QuantB3

/-! Replay of cash, one line per session and submitted order. Only inputs to
the pricing rule are transmitted. No Python fill, execution price or running
balance is passed to this evaluator. -/

namespace QuantB3

def openingPrice (opening slip : Nat) (buy : Bool) : Nat :=
  max 1 ((opening * (if buy then 10000 + slip else 10000 - slip) + 5000) / 10000)

def requestedShares (plan num den lot : Nat) : Nat :=
  plan * num / (den * lot) * lot

def bought (cash price rate lot request : Nat) : Nat :=
  min request (affordable cash price rate lot)

/-- After a corporate action, rounding down to the current lot and clamping to
cash still give a lot multiple, and subtraction cannot discard any debt. -/
theorem settlement_buy (cash opening slip rate lot plan num den : Nat) (hl : 0 < lot) :
    let px := openingPrice opening slip true
    let req := requestedShares plan num den lot
    let q := bought cash px rate lot req
    let cost := purchaseCost q px rate
    lot ∣ q ∧ q ≤ req ∧ cash - cost + cost = cash := by
  have hp : 0 < openingPrice opening slip true := by
    unfold openingPrice
    omega
  have h := buy_clamped cash _ rate lot (requestedShares plan num den lot) hp hl
    (Nat.dvd_mul_left lot _)
  exact ⟨h.1, h.2.1, Nat.sub_add_cancel h.2.2⟩

/-- Rounding of a bounded seller fee cannot make a sale consume cash. -/
theorem settlement_sell (cash gross rate : Nat) (hr : rate ≤ 10000) :
    cash ≤ cash + gross - fee gross rate ∧
    cash + gross - fee gross rate + fee gross rate = cash + gross := by
  have h := Nat.mul_le_mul_left gross hr
  unfold fee
  omega

/-- Closing plan expressed in old shares. Zero opening is reserved for absence. -/
def sharesToSell (held budget close lot : Nat) : Nat :=
  (held - budget / close) / lot * lot

theorem plan_sale (held budget close lot : Nat) :
    lot ∣ sharesToSell held budget close lot ∧ sharesToSell held budget close lot ≤ held := by
  exact ⟨Nat.dvd_mul_left lot _, Nat.le_trans (Nat.div_mul_le_self _ _) (Nat.sub_le _ _)⟩

theorem plan_buy (held budget close slip rate lot : Nat)
    (hl : 0 < lot) (hb : held * close ≤ budget) :
    let px := openingPrice close slip true
    let q := affordable (budget - held * close) px rate lot
    held * close + purchaseCost q px rate ≤ budget := by
  have hp : 0 < openingPrice close slip true := by
    unfold openingPrice
    omega
  have le := (affordable_correct rate lot hl (budget - held * close) _ hp).2.1
  dsimp
  omega

def plan (nav held close bps rate slip lot : Nat) : Int :=
  let budget := nav * bps / 10000
  if held * close ≤ budget then
    Int.ofNat (affordable (budget - held * close) (openingPrice close slip true) rate lot)
  else -Int.ofNat (sharesToSell held budget close lot)

structure Execution where
  code : String
  requested : String
  quantity : Nat
  price : Nat
  charge : Nat
  afterCash : Nat

def execute (cash rate slip lot side plan opening num den delisted : Nat) : Execution := Id.run do
  if delisted = 1 then return ⟨"REJECTED_DELISTED", "x", 0, 0, 0, cash⟩
  if opening = 0 then return ⟨"REJECTED_NO_OPEN", "x", 0, 0, 0, cash⟩
  let req := requestedShares plan num den lot
  if req = 0 then return ⟨"REJECTED_LOT", "0", 0, 0, 0, cash⟩
  let buy := side == 1
  let price := openingPrice opening slip buy
  let qty := if buy then bought cash price rate lot req else req
  if qty = 0 then return ⟨"REJECTED_CASH", toString req, 0, 0, 0, cash⟩
  let gross := qty * price
  let charge := fee gross rate
  let status := if qty = req then "FILLED" else "PARTIAL_CASH"
  let after := if buy then cash - purchaseCost qty price rate else cash + gross - charge
  return ⟨status, toString req, qty, price, charge, after⟩

private def decodeFields (line : String) : IO (List Nat) :=
  (line.splitOn ",").mapM fun x =>
    match x.toNat? with
    | some v => pure v
    | none => throw (IO.userError "Campo não natural")

def settle (path : String) : IO Unit := do
  let lines ← IO.FS.lines path
  let [initial, rate, slip, lot] ← decodeFields (lines[0]?.getD "")
    | throw (IO.userError "Cabeçalho inválido")
  if lot = 0 || rate > 500 || slip > 500 then throw (IO.userError "Parâmetros inválidos")
  let mut cash := initial
  for line in lines[1:] do
    match ← decodeFields line with
    | [0, income] =>
      cash := cash + income
      IO.println s!"D,{cash}"
    | [1, side, plan, opening, num, den, delisted] =>
      if side > 1 || plan = 0 || num = 0 || den = 0 || delisted > 1 then
        throw (IO.userError "Ordem inválida")
      let r := execute cash rate slip lot side plan opening num den delisted
      cash := r.afterCash
      IO.println s!"O,{r.code},{r.requested},{r.quantity},{r.price},{r.charge},{cash}"
    | [2] => IO.println s!"C,{cash}"
    | [3, nav, held, close, bps] =>
      if close = 0 || bps > 10000 then throw (IO.userError "Plano inválido")
      IO.println s!"P,{plan nav held close bps rate slip lot}"
    | _ => throw (IO.userError "Registro inválido")

end QuantB3

def main (args : List String) : IO Unit := do
  let [path] := args | throw (IO.userError "Informe o arquivo de ordens")
  QuantB3.settle path
