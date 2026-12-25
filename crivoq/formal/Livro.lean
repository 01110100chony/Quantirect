import Std

/-! Livro de ações. Valores monetários em centavos. O modelo lê a fita do
mercado e os pesos-alvo em cada decisão. A memória em exame entra somente ao fim. -/

namespace Livro

structure Direito where
  papel : Nat
  ex : Nat
  vencimento : Nat
  valor : Nat
  deriving Repr, DecidableEq

structure Conta where
  caixa : Nat
  direitos : List Direito
  deriving Repr, DecidableEq

def saldo : List Direito → Nat
  | [] => 0
  | d :: ds => d.valor + saldo ds

def devidos (xs : List Direito) (dia : Nat) :=
  xs.filter fun d => decide (d.vencimento ≤ dia)

def futuros (xs : List Direito) (dia : Nat) :=
  xs.filter fun d => decide (dia < d.vencimento)

def pagar (s : Conta) (dia : Nat) : Conta :=
  ⟨s.caixa + saldo (devidos s.direitos dia), futuros s.direitos dia⟩

def patrimonio (s : Conta) (marcas : Nat) : Nat := s.caixa + marcas + saldo s.direitos

theorem separar (xs : List Direito) (dia : Nat) :
    saldo (devidos xs dia) + saldo (futuros xs dia) = saldo xs := by
  unfold devidos futuros
  induction xs with
  | nil => rfl
  | cons d ds ih =>
    by_cases h : d.vencimento ≤ dia
    · simp [h, Nat.not_lt.mpr h, saldo]
      omega
    · simp [h, Nat.lt_of_not_le h, saldo]
      omega

theorem pagamento_preserva_patrimonio (s : Conta) (dia marcas : Nat) :
    patrimonio (pagar s dia) marcas = patrimonio s marcas := by
  have h := separar s.direitos dia
  simp only [patrimonio, pagar]
  omega

theorem direito_pago_sai (s : Conta) (dia : Nat) (d : Direito)
    (vencido : d.vencimento ≤ dia) : d ∉ (pagar s dia).direitos := by
  simp [pagar, futuros, Nat.not_lt.mpr vencido]

theorem pagamento_idempotente (s : Conta) (dia : Nat) :
    pagar (pagar s dia) dia = pagar s dia := by
  have h : devidos (futuros s.direitos dia) dia = [] := by
    apply List.filter_eq_nil_iff.mpr
    intro d hd
    have hp : dia < d.vencimento := of_decide_eq_true (List.mem_filter.mp hd).2
    simp [Nat.not_le.mpr hp]
  have k : futuros (futuros s.direitos dia) dia = futuros s.direitos dia := by
    apply List.filter_eq_self.mpr
    intro d hd
    exact (List.mem_filter.mp hd).2
  simp [pagar,h,k,saldo]

def comprar (s : Conta) (pos q pu taxa : Nat) : Option (Conta × Nat) :=
  if q > 0 ∧ pu > 0 ∧ q * pu + taxa ≤ s.caixa then
    some ({ s with caixa := s.caixa - (q * pu + taxa) }, pos + q)
  else none

def vender (s : Conta) (pos q pu taxa : Nat) : Option (Conta × Nat) :=
  if q > 0 ∧ pu > 0 ∧ q ≤ pos ∧ taxa ≤ q * pu then
    some ({ s with caixa := s.caixa + (q * pu - taxa) }, pos - q)
  else none

theorem compra_valida (s t : Conta) (pos q pu taxa fim : Nat)
    (h : comprar s pos q pu taxa = some (t, fim)) :
    t.caixa + q * pu + taxa = s.caixa ∧ fim = pos + q ∧ t.direitos = s.direitos := by
  unfold comprar at h
  split at h
  · cases h
    simp
    omega
  · contradiction

theorem venda_valida (s t : Conta) (pos q pu taxa fim : Nat)
    (h : vender s pos q pu taxa = some (t, fim)) :
    t.caixa + taxa = s.caixa + q * pu ∧ fim + q = pos ∧ t.direitos = s.direitos := by
  unfold vender at h
  split at h
  · cases h
    simp
    omega
  · contradiction

def financiavel (caixa pu taxa lote : Nat) : Nat :=
  (caixa * 10000 + 4999) / (pu * (10000 + taxa) * lote) * lote

def executarQtd (compra : Bool) (pedido caixa pu taxa lote : Nat) : Nat :=
  if compra then min pedido (financiavel caixa pu taxa lote) else pedido

theorem execucao_limitada (compra : Bool) (pedido caixa pu taxa lote : Nat) :
    executarQtd compra pedido caixa pu taxa lote ≤ pedido := by
  unfold executarQtd
  split
  · exact Nat.min_le_left _ _
  · exact Nat.le_refl _

def conceder (s : Conta) (papel dia vence valor : Nat) : Conta :=
  if valor = 0 then s
  else if dia = vence then { s with caixa := s.caixa + valor }
  else { s with direitos := s.direitos ++ [⟨papel, dia, vence, valor⟩] }

theorem concessao_por_valor (s : Conta) (papel dia vence valor marcas : Nat) :
    patrimonio (conceder s papel dia vence valor) marcas =
      patrimonio s marcas + valor := by
  have h : ∀ xs d, saldo (xs ++ [d]) = saldo xs + d.valor := by
    intro xs d
    induction xs with
    | nil => simp [saldo]
    | cons x xs ih => simp [saldo, ih, Nat.add_assoc]
  unfold conceder patrimonio
  split
  · omega
  · split
    · simp only
      omega
    · simp only [h]
      omega

/- O par papel estável e data ex identifica o direito. O vencimento
   e o montante não são suficientes para distinguir duas emissões. -/
def Direito.chave (d : Direito) := (d.papel, d.ex)

def Unicos (xs : List Direito) := xs.Pairwise (fun x y => x.chave ≠ y.chave)

theorem direito_futuro_preservado (s : Conta) (dia : Nat) (d : Direito)
    (h : dia < d.vencimento) : d ∈ (pagar s dia).direitos ↔ d ∈ s.direitos := by
  simp [pagar, futuros, h]

theorem pagar_nao_duplica (s : Conta) (dia : Nat) (ok : Unicos s.direitos) :
    Unicos (pagar s dia).direitos := by
  exact List.Pairwise.filter _ ok

theorem conceder_nao_duplica (s : Conta) (papel dia vence valor : Nat)
    (ok : Unicos s.direitos) (nova : ∀ d ∈ s.direitos, d.chave ≠ (papel, dia)) :
    Unicos (conceder s papel dia vence valor).direitos := by
  unfold conceder
  split
  · exact ok
  · split
    · exact ok
    · apply List.pairwise_append.mpr
      refine ⟨ok, by simp, ?_⟩
      intro a ha b hb
      have eq : b = ⟨papel, dia, vence, valor⟩ := by simpa using hb
      rw [eq]
      exact nova a ha

private theorem chave_unica (xs : List Direito) (x y : Direito) (ok : Unicos xs)
    (hx : x ∈ xs) (hy : y ∈ xs) (chave : x.chave = y.chave) : x = y := by
  induction xs with
  | nil => contradiction
  | cons h xs ih =>
    have hp := List.pairwise_cons.mp ok
    rcases List.mem_cons.mp hx with a|a <;> rcases List.mem_cons.mp hy with b|b
    · exact a.trans b.symm
    · subst x
      exact False.elim (hp.1 y b chave)
    · subst y
      exact False.elim (hp.1 x a chave.symm)
    · exact ih hp.2 a b

theorem pago_sai_por_chave (s : Conta) (dia : Nat) (x : Direito) (ok : Unicos s.direitos)
    (hx : x ∈ s.direitos) (devido : x.vencimento ≤ dia) :
    ∀ y ∈ (pagar s dia).direitos, x.chave ≠ y.chave := by
  intro y hy chave
  have eq := chave_unica _ _ _ ok hx (List.mem_filter.mp hy).1 chave
  exact direito_pago_sai s dia x devido (eq.symm ▸ hy)

def desdobrar (antes num den : Nat) : Option Nat :=
  if den > 0 ∧ antes * num % den = 0 then some (antes * num / den) else none

theorem desdobramento_exato (antes num den depois : Nat)
    (h : desdobrar antes num den = some depois) : depois * den = antes * num := by
  unfold desdobrar at h
  split at h
  · rename_i ativo
    cases h
    exact Nat.div_mul_cancel (Nat.dvd_of_mod_eq_zero ativo.2)
  · contradiction

#print axioms direito_futuro_preservado
#print axioms pagar_nao_duplica
#print axioms conceder_nao_duplica
#print axioms pago_sai_por_chave
#print axioms desdobramento_exato

#print axioms separar
#print axioms pagamento_preserva_patrimonio
#print axioms direito_pago_sai
#print axioms pagamento_idempotente
#print axioms compra_valida
#print axioms venda_valida
#print axioms execucao_limitada
#print axioms concessao_por_valor
end Livro

namespace Livro

structure Papel where
  ticker : Nat
  pos : Nat := 0
  ultima : Nat := 0
  saiu : Bool := false

structure Barra where
  abertura : Nat
  num : Nat
  den : Nat

structure Plano where
  sinal : Nat
  codigo : Nat
  compra : Bool
  quantidade : Nat

structure Param where
  taxa : Nat
  slip : Nat
  lote : Nat
  top : Nat
  teto : Nat

structure Linha where
  dia : Nat
  tag : Nat
  nome : String
  campos : List (String × Nat)

abbrev Papeis := Std.TreeMap Nat Papel
abbrev Barras := Std.TreeMap Nat Barra

def exigir (b : Bool) (msg : String) : IO Unit := do
  unless b do throw (IO.userError msg)

def ler (s : String) : IO (List Nat) :=
  (s.trim.splitOn ",").mapM fun x => do
    let some n := x.toNat? | throw (IO.userError "campo inválido")
    pure n

def ordem (dia : Nat) (p : Plano) (ticker estado pedidoMaisUm executada : Nat) : Linha :=
  ⟨dia, 5, "ordem",
    [("signal_date", p.sinal), ("symbol", p.codigo), ("ticker", ticker),
     ("side", if p.compra then 1 else 0), ("planned_qty",p.quantidade),
     ("status",estado), ("requested_qty+1",pedidoMaisUm), ("filled_qty",executada)]⟩

def executar (dia : Nat) (cfg : Param) (s : Conta) (ativos : Papeis)
    (barras : Barras) (p : Plano) (linhas : Array Linha) :
    IO (Conta × Papeis × Array Linha) := do
  let a := ativos.getD p.codigo { ticker := p.codigo }
  let recusa := fun (status req : Nat) =>
    (s, ativos, linhas.push (ordem dia p a.ticker status req 0))
  if a.saiu then return recusa 1 0
  let some b := barras.get? p.codigo | return recusa 2 0
  let pedido := p.quantidade * b.num / (b.den * cfg.lote) * cfg.lote
  if pedido = 0 then return recusa 3 1
  let fator := if p.compra then 10000 + cfg.slip else 10000 - cfg.slip
  let pu := max 1 ((b.abertura * fator + 5000) / 10000)
  let q := executarQtd p.compra pedido s.caixa pu cfg.taxa cfg.lote
  if q = 0 then return recusa 4 (pedido+1)
  let bruto := q * pu
  let taxa := (bruto * cfg.taxa + 5000) / 10000
  let proximo := if p.compra then comprar s a.pos q pu taxa else vender s a.pos q pu taxa
  let some (c, pos) := proximo
    | throw (IO.userError s!"{dia} compra sem caixa ou venda sem cobertura, papel {p.codigo}")
  let desvio := (pu - b.abertura + (b.abertura - pu)) * q
  let status := if pedido = q then 5 else 6
  let linhas := linhas.push (ordem dia p a.ticker status (pedido+1) q)
  let neg := Linha.mk dia 6 "negócio"
    [("signal_date",p.sinal), ("symbol",p.codigo), ("ticker",a.ticker),
     ("side", if p.compra then 1 else 0), ("qty",q), ("open_cents",b.abertura),
     ("price_cents",pu), ("notional_cents",bruto), ("fee_cents",taxa),
     ("slippage_cents",desvio), ("cash_after_cents",c.caixa), ("position_after",pos)]
  return (c, ativos.insert p.codigo { a with pos }, linhas.push neg)

def fechar (dia : Nat) (s : Conta) (ativos : Papeis) (barras : Barras)
    (antes disponivel : Nat) (linhas : Array Linha) : Array Linha := Id.run do
  let mut valor := 0
  let mut itens := #[]
  for (id, a) in ativos.toList do
    if a.pos > 0 then
      valor := valor + a.pos * a.ultima
      let antigo := if barras.contains id then 0 else 1
      itens := itens.push (Linha.mk dia 8 "posição" [("symbol",id), ("positions",a.pos),
                            ("stale_symbols",antigo)])
  let fim := Linha.mk dia 7 "fechamento"
    [("day_inflow_cents",disponivel - antes), ("cash_before_orders_cents",disponivel),
     ("cash_cents",s.caixa), ("securities_cents",valor), ("receivables_cents",saldo s.direitos),
     ("equity_cents",patrimonio s valor)]
  return (linhas.push fim) ++ itens


def acao (dia fase id codigo novo preco : Nat) (conta : Conta) (ps : Papeis)
    (saida : Array Linha) : IO (Conta × Papeis × Array Linha) := do
  let mut s := conta
  let mut ativos := ps
  let mut linhas := saida
  let a := ativos.getD id { ticker := id }
  exigir (fase = 1 && !a.saiu && codigo = a.ticker) s!"{dia} evento fora da vigência"
  if novo = 0 then
    let credito := a.pos * preco
    s := { s with caixa := s.caixa + credito }
    ativos := ativos.insert id { a with pos := 0, saiu := true }
    linhas := linhas.push ⟨dia,2,"deslistagem",
      [("symbol",id), ("ticker",codigo), ("delist_cents",preco), ("old_qty",a.pos),
       ("new_qty",0), ("proceeds_cents",credito), ("dividend_cents",0)]⟩
  else
    ativos := ativos.insert id { a with ticker := novo }
    linhas := linhas.push ⟨dia,3,"troca de código",
      [("symbol",id), ("ticker",codigo), ("new_symbol",novo), ("old_qty",a.pos),
       ("new_qty",a.pos), ("proceeds_cents",0), ("dividend_cents",0)]⟩
  return (s, ativos, linhas)

def cotacao (dia fase id codigo abertura fecho num den divN divD vence : Nat)
    (conta : Conta) (ps : Papeis) (bs : Barras) (saida : Array Linha) :
    IO (Conta × Papeis × Barras × Array Linha) := do
  let mut s := conta
  let mut ativos := ps
  let mut linhas := saida
  let mut barras := bs
  let a := ativos.getD id { ticker := id }
  exigir ((fase = 1 || fase = 2) && !a.saiu && codigo = a.ticker &&
          !(barras.contains id)) s!"{dia} barra incompatível com o papel {id}"
  exigir (abertura > 0 && fecho > 0 && num > 0 && den > 0 && divD > 0 && vence ≥ dia)
    s!"{dia} cotação ou provento inválido"
  let some pos := desdobrar a.pos num den | throw (IO.userError s!"{dia} fração de ação")
  barras := barras.insert id ⟨abertura,num,den⟩
  let valor := (a.pos * divN * 2 + divD) / (2 * divD)
  if valor > 0 || pos != a.pos then
    let pago := if dia = vence then valor else 0
    exigir (s.direitos.all (fun d => d.chave != (id, dia))) s!"{dia} direito duplicado"
    s := conceder s id dia vence valor
    linhas := linhas.push ⟨dia,4,"ajuste",
      [("symbol",id), ("old_qty",a.pos), ("new_qty",pos), ("dividend_cents",valor),
       ("paid_cents",pago), ("pay_date",if valor > 0 then vence else 0)]⟩
  ativos := ativos.insert id { a with pos, ultima := fecho }
  return (s, ativos, barras, linhas)

structure Estado where
  s : Conta
  ativos : Papeis := {}
  barras : Barras := {}
  linhas : Array Linha := #[]
  fila : Array Plano := #[]
  antes : Nat := 0
  dia : Nat := 0
  fechados : Nat := 0
  fase : Nat := 0


def pares : List Nat → Option (List (Nat × Nat))
  | [] => some []
  | id :: peso :: xs => return (id,peso) :: (← pares xs)
  | _ => none

def planejar (cfg : Param) (e : Estado) (xs : List Nat) : IO Estado := do
  exigir (e.dia > 0 && e.fase = 0) s!"{e.dia} decisão fora de ordem"
  let some alvos := pares xs | throw (IO.userError "alvos incompletos")
  let mut pesos : Std.TreeMap Nat Nat := {}
  let mut soma := 0
  let mut positivos := 0
  for (id,peso) in alvos do
    exigir (id > 0 && peso ≤ cfg.teto && !pesos.contains id) s!"{e.dia} peso inválido"
    soma := soma + peso
    if peso > 0 then positivos := positivos + 1
    pesos := pesos.insert id peso
  exigir (soma ≤ 10000 && positivos ≤ cfg.top) s!"{e.dia} cesta inválida"
  let mut marcas := 0
  for (id,a) in e.ativos.toList do
    if a.pos > 0 then
      marcas := marcas + a.pos * a.ultima
      if !pesos.contains id then pesos := pesos.insert id 0
  let nav := patrimonio e.s marcas
  let mut compras : Array Plano := #[]
  let mut vendas : Array Plano := #[]
  let mut linhas := e.linhas
  for (id,peso) in pesos.toList do
    if !e.barras.contains id then
      linhas := linhas.push ⟨e.dia,11,"bloqueio",[("blocked_symbols",id)]⟩
    else
      let a := e.ativos.getD id { ticker := id }
      let verba := nav * peso / 10000
      let base := a.pos * a.ultima
      if verba ≥ base then
        let preco := max 1 ((a.ultima * (10000 + cfg.slip) + 5000) / 10000)
        let q := financiavel (verba - base) preco cfg.taxa cfg.lote
        if q > 0 then compras := compras.push ⟨e.dia,id,true,q⟩
      else
        let q := (a.pos - verba / a.ultima) / cfg.lote * cfg.lote
        if q > 0 then vendas := vendas.push ⟨e.dia,id,false,q⟩
  let fila := vendas ++ compras
  for p in fila do
    linhas := linhas.push ⟨e.dia,12,"plano",
      [("symbol",p.codigo), ("side",if p.compra then 1 else 0), ("planned_qty",p.quantidade)]⟩
  return { e with fila, linhas, fase := 3 }

def passo (cfg : Param) (e : Estado) (row : List Nat) : IO Estado := do
  match row with
  | [0,d] =>
    exigir ((e.fase = 0 || e.fase = 3) && d > e.dia) s!"{d} calendário divergente"
    let mut linhas := e.linhas
    for r in devidos e.s.direitos d do
      linhas := linhas.push ⟨d,1,"pagamento",
        [("symbol",r.papel), ("ex_date",r.ex), ("pay_date",r.vencimento),
         ("amount_cents",r.valor), ("paid_cents",r.valor), ("dividend_cents",0)]⟩
    return { e with linhas, dia := d, fase := 1, barras := {}, antes := e.s.caixa, s := pagar e.s d }
  | [1,id,codigo,novo,preco] =>
    let (s, ativos, linhas) ← acao e.dia e.fase id codigo novo preco e.s e.ativos e.linhas
    return { e with s, ativos, linhas }
  | [2,id,codigo,abertura,fecho,num,den,divN,divD,vence] =>
    let (s, ativos, barras, linhas) ← cotacao e.dia e.fase id codigo abertura fecho num den
      divN divD vence e.s e.ativos e.barras e.linhas
    return { e with s, ativos, barras, linhas, fase := 2 }
  | [3] =>
    exigir (e.fase = 1 || e.fase = 2) s!"{e.dia} fechamento inesperado"
    let mut s := e.s
    let mut ativos := e.ativos
    let mut linhas := e.linhas
    for p in e.fila do
      let (proxima, ps, saida) ← executar e.dia cfg s ativos e.barras p linhas
      s := proxima
      ativos := ps
      linhas := saida
    let saida := fechar e.dia s ativos e.barras e.antes e.s.caixa linhas
    return { e with s, ativos, fila := #[], linhas := saida, fase := 0, fechados := e.fechados + 1 }
  | 4 :: xs => planejar cfg e xs
  | _ => throw (IO.userError s!"{e.dia} operação não reconhecida")

def reproduzir (caminho : String) : IO (Array Linha × Nat) := do
  let arquivo ← IO.FS.lines caminho
  let [caixa, taxa, slip, lote, n, top, teto] ← ler (arquivo[0]?.getD "")
    | throw (IO.userError "cabeçalho de mercado inválido")
  exigir (caixa > 0 && taxa ≤ 500 && slip ≤ 500 && (lote = 1 || lote = 100) && n > 0 &&
          top > 0 && top ≤ 100 && teto > 0 && teto ≤ 10000)
    "parâmetros inválidos"
  let cfg : Param := ⟨taxa, slip, lote, top, teto⟩
  let mut e : Estado := { s := ⟨caixa, []⟩ }
  for linha in arquivo[1:] do
    e ← passo cfg e (← ler linha)
  let ⟨s, ativos, _, saida, fila, _, dia, fechados, fase⟩ := e
  let mut linhas := saida
  exigir ((fase = 0 || fase = 3) && fechados = n) "faltou sessão no mercado"
  for p in fila do
    let a := ativos.getD p.codigo { ticker := p.codigo }
    linhas := linhas.push (ordem dia p a.ticker 7 0 0)
  for (id, a) in ativos.toList do
    if a.pos > 0 then
      linhas := linhas.push ⟨dia,9,"posição final",[("symbol",id), ("positions",a.pos)]⟩
  for d in s.direitos do
    linhas := linhas.push ⟨dia,10,"direito pendente",
      [("symbol",d.papel), ("ex_date",d.ex), ("pay_date",d.vencimento), ("amount_cents",d.valor)]⟩
  return (linhas, fechados)

end Livro

namespace Livro

def comparar (memoria : String) (linhas : Array Linha) : IO Unit := do
  let registros ← IO.FS.lines memoria
  for i in [:linhas.size] do
    let some e := linhas[i]? | throw (IO.userError "índice interno")
    let some linha := registros[i]? | throw (IO.userError s!"{e.dia} faltou {e.nome}")
    let d :: tag :: campos ← ler linha | throw (IO.userError s!"{e.dia} registro inválido")
    if d = e.dia && e.tag != tag && tag = 1 then
      throw (IO.userError s!"{d} pagamento adicional ou antecipado")
    if d = e.dia && e.tag != tag && e.tag = 1 then
      throw (IO.userError s!"{d} pagamento devido ausente")
    exigir (e.dia = d && e.tag = tag)
      s!"{min e.dia d} sequência divergente, esperado {e.nome} ({e.tag}) em {e.dia}, recebido tipo {tag} em {d}"
    exigir (campos.length = e.campos.length) s!"{d} campos em {e.nome}"
    for valor in campos, (nome, previsto) in e.campos do
      exigir (valor = previsto) s!"{d} {e.nome} {nome}, esperado {previsto}, recebido {valor}"
  exigir (registros.size = linhas.size) "registros excedentes após o fechamento"

end Livro

def main (args : List String) : IO Unit := do
  let [mercado, memoria] := args | throw (IO.userError "informe mercado e memória")
  let (linhas, dias) ← Livro.reproduzir mercado
  Livro.comparar memoria linhas
  IO.println s!"OK {dias} {linhas.size}"
