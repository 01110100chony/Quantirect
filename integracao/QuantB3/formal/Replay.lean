import QuantB3

/-!
Restricted replay protocol. No version choice, filter, score, input reading,
decision index or allocation is supplied by the Python driver.
-/

namespace QuantB3

private def readNat (field s : String) : Except String Nat :=
  match s.toNat? with
  | none => .error s!"{field}: esperado inteiro não negativo"
  | some n => .ok n

private def readPositive (field s : String) : Except String Nat := do
  let n ← readNat field s
  if n = 0 then throw s!"{field}: esperado inteiro positivo"
  return n

private def cents (field s : String) (positive : Bool) : Except String (Option Q) := do
  let n ← if positive then readPositive field s else readNat field s
  return some (Std.Internal.mkRat (Int.ofNat n) 100)

private def rational (field num den : String) : Except String (Option Q) := do
  let d ← readPositive (field ++ ".den") den
  if num = "x" then return none
  match num.toInt? with
  | none => throw s!"{field}.num: esperado inteiro com sinal ou x"
  | some n => return some (Std.Internal.mkRat n d)

private def checkSymbol (sym : String) : Except String Unit := do
  if sym.length < 3 || sym.length > 12 ||
    !sym.toList.all (fun c => c.isUpper || c.isDigit) then
    throw "símbolo inválido"

private structure Session where
  ordinal : Nat
  month : Nat

/-- Microseconds since 0001-01-01 00:00 local time at UTC-03:00.
The decision closes at 20:00 exactly, including this microsecond. -/
private def cutoff (d : Session) : Nat := (d.ordinal - 1) * 86400000000 + 72000000000

private def readSessions (input : String) : Except String (Array Session) := do
  let mut days := #[]
  let mut prev := 0
  let mut prevMonth := 0
  for line in input.splitOn "\n" do
    if line.trim.isEmpty then continue
    let [ord, ym] := line.trim.splitOn "," | throw "sessão inválida"
    let day ← readPositive "ordinal" ord
    let month ← readPositive "mês" ym
    if day ≤ prev || month < prevMonth then throw "sessões fora de ordem"
    days := days.push {ordinal := day, month := month : Session}
    prev := day
    prevMonth := month
  if days.isEmpty then throw "calendário vazio"
  return days

/-- Gregorian ordinal 1 was a Monday. A weekly bucket starts every Monday. -/
private def decisionDays (sessions : Array Session) (frequency : String) :
    Except String (Array Nat) := do
  let mut dates := #[]
  let mut last := none
  for i in [:sessions.size] do
    let some day := sessions[i]? | throw "índice de sessão inválido"
    let key ← match frequency with
      | "daily" => pure day.ordinal
      | "weekly" => pure ((day.ordinal - 1) / 7)
      | "monthly" => pure day.month
      | _ => throw "frequência desconhecida"
    if last != some key then
      dates := dates.push i
      last := some key
  return dates

private def readMarket (input : String) (n : Nat) : Except String (List String × Market) := do
  let mut bars : Std.HashMap (String × Nat) Bar := {}
  let mut symbols : Std.HashSet String := {}
  for line in input.splitOn "\n" do
    if line.trim.isEmpty then continue
    let [idx, sym, px, vol, sn, sd] := line.trim.splitOn "," | throw "barra inválida"
    let i ← readNat "index" idx
    checkSymbol sym
    if i ≥ n then throw "barra fora do calendário"
    if bars.contains (sym, i) then throw s!"barra duplicada {sym} em {i}"
    let bar : Bar := {
      close := ← cents "close_cents" px true
      volume := ← cents "volume_cents" vol false
      splitNum := ← readPositive "splitNum" sn
      splitDen := ← readPositive "splitDen" sd
    }
    bars := bars.insert (sym, i) bar
    symbols := symbols.insert sym
  if bars.isEmpty then throw "nenhuma observação fornecida"
  let index := bars
  return (symbols.toList.mergeSort, fun sym i => index.getD (sym, i) {})

private def readDocuments (input : String) : Except String Documents := do
  let mut rows : Std.HashMap String (List Filing) := {}
  let mut seen : Std.HashSet (String × Nat × Nat) := {}
  for line in input.splitOn "\n" do
    if line.trim.isEmpty then continue
    let [sym, period, stamp, source, pn, pd, rn, rd] := line.trim.splitOn ","
      | throw "divulgação inválida"
    checkSymbol sym
    let f : Filing := {
      period := ← readPositive "period" period
      available := ← readNat "available" stamp
      sourceKey := source
      profit := ← rational "profit" pn pd
      roe := ← rational "roe" rn rd
    }
    if source.isEmpty || (f.profit.isNone && f.roe.isNone) then
      throw "divulgação sem fonte ou sem métricas"
    if (f.period - 1) * 86400000000 > f.available then
      throw "divulgação anterior ao período"
    let key := (sym, f.period, f.available)
    if seen.contains key then throw "duas versões recebidas no mesmo instante"
    seen := seen.insert key
    rows := rows.insert sym (f :: rows.getD sym [])
  let index := rows
  return fun sym => index.getD sym []

private def showQ (x : Option Q) : String := (x.map toString).getD "x"

private def versionText (f : Filing) : String :=
  String.intercalate "," [toString f.period, toString f.available,
    f.sourceKey, showQ f.profit, showQ f.roe]

/-- Probe the exact value at every distinct leaf of the logical expression
including lagged expressions, regardless of filter outcome. -/
abbrev Probe := (d : Dim) × Signal d

private def readings (p : Rule) {d : Dim} (s : Signal d) (probes : List Probe)
    (t : Nat) (sym : String) (h : History) : String :=
  let f := ((evalRule p h t).map toString).getD "x"
  let score := showQ (evalSignal s h t)
  let xs := probes.map (fun q => showQ (evalSignal q.2 h t))
  String.intercalate "," (["Q", toString t, sym, f, score] ++ xs)

/-- The version stream is losslessly encoded as an initial observation and all
changes. This avoids duplicating the source key for long stretches of sessions. -/
def replay (p : Rule) {d : Dim} (s : Signal d) (probes : List Probe) (descending : Bool)
    (top cap : Nat) (frequency : String) (args : List String) : IO Unit := do
  let [barsPath, calendarPath, filingsPath] := args
    | throw (IO.userError "Uso: <barras> <calendário> <divulgações>")
  let days ← IO.ofExcept (readSessions (← IO.FS.readFile calendarPath))
  let (symbols, raw) ← IO.ofExcept (readMarket (← IO.FS.readFile barsPath) days.size)
  let docs ← IO.ofExcept (readDocuments (← IO.FS.readFile filingsPath))
  let dates ← IO.ofExcept (decisionDays days frequency)
  let clock := fun t => (days[t]?.map cutoff).getD 0
  for i in [:days.size] do
    IO.println s!"C,{i},{clock i}"
  for sym in symbols do
    let rows := docs sym
    let mut last := none
    for i in [:days.size] do
      let filing := asOf rows (clock i)
      let key := filing.map (fun f => (f.period, f.available))
      if i == 0 || last != key then
        let entry := (filing.map versionText).getD "x"
        IO.println s!"F,{sym},{i},{entry}"
        last := key
  let m := filingMarket raw clock docs
  for t in dates do
    for sym in symbols do
      if (raw sym t).close.isSome then IO.println (readings p s probes t sym (m sym))
  for t in dates do
    let picks := basket p s descending top cap symbols m t
    let targets := picks.map (fun item => item.1 ++ "=" ++ toString item.2)
    IO.println (String.intercalate "," (toString t :: targets))

end QuantB3
