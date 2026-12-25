import Std

/- Contrato ordens/0.3. Um preço observado é um grupo por instrumento,
   métrica e instante. Os registros de cada grupo têm chaves (instante
   conhecido, revisão), com corte inclusivo. Os carimbos chegam já em UTC. -/
namespace Ordens

structure Preco where
  conhecido : Nat
  versao : Nat
  pu : Nat
  deriving DecidableEq

def chave (x : Preco) := (x.conhecido, x.versao)
def melhor (x y : Preco) : Preco :=
  if x.conhecido < y.conhecido ∨
    (x.conhecido = y.conhecido ∧ x.versao < y.versao) then y else x

def selecionar (xs : List Preco) : Option Preco :=
  if (xs.map chave).Nodup then
    match xs with
    | [] => none
    | h :: t => some (t.foldl melhor h)
  else none

def ate (t : Nat) (xs : List Preco) := xs.filter fun x => decide (x.conhecido ≤ t)

theorem empate (xs : List Preco) (h : ¬ (xs.map chave).Nodup) :
    selecionar xs = none := by simp [selecionar, h]

theorem desempate (a b : Preco) (h : a.conhecido = b.conhecido)
    (maior : a.versao < b.versao) : melhor a b = b := by simp [melhor, h, maior]

theorem selecao_estavel (t : Nat) (xs ys : List Preco)
    (futuro : ∀ y ∈ ys, t < y.conhecido) :
    selecionar (ate t (xs ++ ys)) = selecionar (ate t xs) := by
  have vazio : ate t ys = [] := by
    apply List.filter_eq_nil_iff.mpr
    intro y hy
    simp [Nat.not_le.mpr (futuro y hy)]
  unfold ate at *
  rw [List.filter_append, vazio, List.append_nil]

theorem congelamento {α : Type} (decidir : Option Preco → α) (t : Nat)
    (xs ys : List Preco) (futuro : ∀ y ∈ ys, t < y.conhecido) :
    decidir (selecionar (ate t (xs ++ ys))) = decidir (selecionar (ate t xs)) :=
  congrArg decidir (selecao_estavel t xs ys futuro)

/- Estado de uma instrução concreta de quantidade ou orçamento, em
   unidades mínimas e centavos. O estoque é local ao instrumento.
   Uma tentativa numerada autoriza um ou mais preenchimentos parciais. -/
structure Plano where
  ativo : Nat
  compra : Bool
  lote : Nat
  escala : Nat
  porVerba : Bool
  limite : Nat
  tentativa : Nat := 0
  realizado : Nat := 0
  gasto : Nat := 0
  deriving Inhabited

structure Negocio where
  ativo : Nat
  tentativa : Nat
  compra : Bool
  q : Nat
  pu : Nat
  tarifa : Nat

def valor (p : Plano) (n : Negocio) : Nat :=
  if n.compra then (n.q*n.pu+p.escala-1)/p.escala else n.q*n.pu/p.escala

def teto (p : Plano) : Prop :=
  (if p.porVerba then p.gasto else p.realizado) ≤ p.limite
instance (p : Plano) : Decidable (teto p) := by unfold teto; infer_instance

def acumular (p : Plano) (n : Negocio) : Plano :=
  { p with realizado := p.realizado + n.q,
           gasto := p.gasto + (if n.compra then valor p n + n.tarifa else 0) }

def consistente (p : Plano) (n : Negocio) : Prop :=
  p.ativo = n.ativo ∧ p.compra = n.compra ∧ n.tentativa = p.tentativa ∧
  p.tentativa > 0 ∧ p.escala > 0 ∧ p.lote > 0 ∧ n.q > 0 ∧ n.pu > 0 ∧
  n.q % p.lote = 0 ∧ teto (acumular p n)
instance (p : Plano) (n : Negocio) : Decidable (consistente p n) := by
  unfold consistente
  infer_instance

structure Conta where
  plano : Plano
  caixa : Nat
  pos : Nat

def entrada (p : Plano) (n : Negocio) := if n.compra then 0 else valor p n
def saida (p : Plano) (n : Negocio) := (if n.compra then valor p n else 0) + n.tarifa
def comprada (n : Negocio) := if n.compra then n.q else 0
def vendida (n : Negocio) := if n.compra then 0 else n.q

def passo (s : Conta) (n : Negocio) : Option Conta :=
  if consistente s.plano n ∧
     saida s.plano n ≤ s.caixa + entrada s.plano n ∧ vendida n ≤ s.pos then
    some ⟨acumular s.plano n, s.caixa + entrada s.plano n - saida s.plano n,
          s.pos + comprada n - vendida n⟩
  else none

theorem conservacao (s r : Conta) (n : Negocio) (h : passo s n = some r) :
    r.caixa + saida s.plano n = s.caixa + entrada s.plano n ∧
    r.pos + vendida n = s.pos + comprada n := by
  unfold passo at h
  split at h
  · cases h
    constructor <;> simp only <;> omega
  · contradiction

theorem contrato (s r : Conta) (n : Negocio) (h : passo s n = some r) :
    s.plano.ativo = n.ativo ∧ s.plano.compra = n.compra ∧
    n.tentativa = s.plano.tentativa ∧ s.plano.tentativa > 0 ∧
    n.q % s.plano.lote = 0 ∧ r.plano.realizado = s.plano.realizado + n.q ∧
    r.plano.gasto = s.plano.gasto + (if n.compra then valor s.plano n + n.tarifa else 0) ∧
    teto r.plano := by
  unfold passo at h
  split at h
  · rename_i ok
    obtain ⟨⟨a,b,c,d,_,_,_,_,e,f⟩,_,_⟩ := ok
    cases h
    exact ⟨a,b,c,d,e,rfl,rfl,f⟩
  · contradiction

theorem sem_tentativa (s : Conta) (n : Negocio) (h : s.plano.tentativa = 0) :
    passo s n = none := by simp [passo, consistente, h]

#print axioms empate
#print axioms desempate
#print axioms selecao_estavel
#print axioms congelamento
#print axioms conservacao
#print axioms contrato
#print axioms sem_tentativa

end Ordens

namespace Ordens

private theorem candidato (xs : List Preco) (a : Preco) :
    xs.foldl melhor a ∈ a :: xs := by
  induction xs generalizing a with
  | nil => simp
  | cons b xs ih =>
    have rec := ih (melhor a b)
    simp only [List.foldl_cons, List.mem_cons] at *
    rcases rec with h|h
    · rw [h]
      unfold melhor
      split <;> simp
    · exact Or.inr (Or.inr h)

theorem elegibilidade (t : Nat) (xs : List Preco) (x : Preco)
    (selecionado : selecionar (ate t xs) = some x) :
    x ∈ xs ∧ x.conhecido ≤ t := by
  have mem : x ∈ ate t xs := by
    generalize ate t xs = lista at *
    unfold selecionar at selecionado
    split at selecionado
    · cases lista with
      | nil => contradiction
      | cons a ys =>
        simp at selecionado
        rw [← selecionado]
        exact candidato ys a
    · contradiction
  simpa [ate] using mem

private def menorIgual (a b : Preco) :=
  a.conhecido < b.conhecido ∨ (a.conhecido = b.conhecido ∧ a.versao ≤ b.versao)

private theorem maior (xs : List Preco) (a b : Preco)
    (h : b ∈ a :: xs) : menorIgual b (xs.foldl melhor a) := by
  induction xs generalizing a b with
  | nil => simp at h; simp [h, menorIgual]
  | cons z xs ih =>
    rw [List.foldl_cons]
    have rec := ih (melhor a z) (melhor a z) (by simp)
    simp only [List.mem_cons] at h
    generalize mel : melhor a z = m at *
    rcases h with rfl|rfl|h
    · unfold melhor at mel
      unfold menorIgual at *
      split at mel <;> subst m <;> omega
    · unfold melhor at mel
      unfold menorIgual at *
      split at mel <;> subst m <;> omega
    · exact ih m b (by simp [h])

theorem versao_maxima (t : Nat) (xs : List Preco) (x b : Preco)
    (selecionado : selecionar (ate t xs) = some x)
    (origem : b ∈ xs) (ok : b.conhecido ≤ t) :
    b.conhecido < x.conhecido ∨ (b.conhecido = x.conhecido ∧ b.versao ≤ x.versao) := by
  have mem : b ∈ ate t xs := by simp [ate, origem, ok]
  generalize ate t xs = lista at *
  unfold selecionar at selecionado
  split at selecionado
  · cases lista with
    | nil => contradiction
    | cons a ys =>
      simp at selecionado
      rw [← selecionado]
      exact maior ys a b mem
  · contradiction

#print axioms elegibilidade
#print axioms versao_maxima


/- Premissas da pré-alocação: patrimônio marcado antes do lote,
   mesma marca e preço de compra. Os grupos usam o mesmo teto. -/
structure Restricoes where
  caixa : Nat
  nav : Nat
  exposto : Nat
  maior : Nat
  lote : Nat
  preco : Nat
  taxa : Nat
  teto : Nat
  maxLotes : Nat

def bruto (p : Restricoes) (n : Nat) := n * p.lote * p.preco
def custo (p : Restricoes) (n : Nat) := (bruto p n * p.taxa + 5000) / 10000
def viavel (p : Restricoes) (n : Nat) : Prop :=
  n ≤ p.maxLotes ∧
  bruto p n + custo p n ≤ p.caixa ∧
  (p.exposto + bruto p n) * 10000 ≤ p.teto * (p.nav - custo p n) ∧
  p.maior * 10000 ≤ p.teto * (p.nav - custo p n)

instance (p : Restricoes) (n : Nat) : Decidable (viavel p n) := by
  unfold viavel
  infer_instance

private theorem menor_viavel (p : Restricoes) (n m : Nat)
    (ord : n ≤ m) (h : viavel p m) : viavel p n := by
  have b : bruto p n ≤ bruto p m :=
    Nat.mul_le_mul_right p.preco (Nat.mul_le_mul_right p.lote ord)
  have c : custo p n ≤ custo p m := by
    unfold custo
    have aux := Nat.mul_le_mul_right p.taxa b
    omega
  have limite := Nat.mul_le_mul_left p.teto (Nat.sub_le_sub_left c p.nav)
  have ex := Nat.mul_le_mul_right 10000 (Nat.add_le_add_left b p.exposto)
  exact ⟨Nat.le_trans ord h.1, Nat.le_trans (Nat.add_le_add b c) h.2.1,
    Nat.le_trans ex (Nat.le_trans h.2.2.1 limite), Nat.le_trans h.2.2.2 limite⟩

def aceito (p : Restricoes) (n : Nat) : Bool := decide (viavel p n ∧ ¬ viavel p (n+1))

theorem lote_maximo (p : Restricoes) (n : Nat) (ok : aceito p n = true) :
    viavel p n ∧ ∀ m, viavel p m → m ≤ n := by
  unfold aceito at ok
  obtain ⟨a,b⟩ := of_decide_eq_true ok
  refine ⟨a, ?_⟩
  intro m h
  exact Nat.le_of_not_lt (fun maior => b (menor_viavel p _ m maior h))

#print axioms lote_maximo


-- Trilhas recebem o identificador estável de cada instrumento e os
-- identificadores de compromisso e tentativa mapeados para inteiros.
def exigir (b : Bool) (msg : String) : IO Unit := do
  unless b do throw (IO.userError msg)

def ler (s : String) : IO (List Nat) :=
  (s.trim.splitOn ",").mapM fun x => do
    let some n := x.toNat? | throw (IO.userError "inteiro inválido")
    pure n

structure Estado where
  caixa : Nat
  pos : Std.HashMap Nat Nat := {}
  planos : Std.HashMap Nat Plano := {}
  tentativas : Std.HashSet Nat := {}
  precos : List Preco := []
  total : Nat := 0

def inicio (s : Estado) (d : Nat) (xs : List Nat) : IO Estado := do
  let pos := s.pos
  let [a,q] := xs | throw (IO.userError s!"colunas {d}")
  exigir (d == 0 && !pos.contains a) s!"posicao inicial {d}"
  pure {s with pos := pos.insert a q}

def plano (s : Estado) (d : Nat) (xs : List Nat) : IO Estado := do
  let planos := s.planos
  let [id,a,lado,lote,escala,verba,limite] := xs | throw (IO.userError s!"colunas {d}")
  exigir (id > 0 && !planos.contains id && lote > 0 && escala > 0 && lado ≤ 1 &&
    verba ≤ 1 && (verba == 0 || lado == 1)) s!"compromisso {d}"
  pure {s with planos := planos.insert id { ativo := a, compra := lado == 1, lote, escala, porVerba := verba == 1, limite }}

def tentar (s : Estado) (d : Nat) (xs : List Nat) : IO Estado := do
  let planos := s.planos
  let tentativas := s.tentativas
  let [id,a,t] := xs | throw (IO.userError s!"colunas {d}")
  let some p := planos[id]? | throw (IO.userError s!"sem compromisso {d}")
  exigir (p.ativo == a && t > 0 && !tentativas.contains t) s!"tentativa {d}"
  pure {s with planos := planos.insert id {p with tentativa := t}, tentativas := tentativas.insert t}

def liquidar (s : Estado) (d : Nat) (xs : List Nat) : IO Estado := do
  let caixa := s.caixa
  let pos := s.pos
  let planos := s.planos
  let total := s.total
  let [id,a,t,lado,q,pu,taxa,saldo,estoque] := xs | throw (IO.userError s!"colunas {d}")
  let some p := planos[id]? | throw (IO.userError s!"negocio sem compromisso {d}")
  let n : Negocio := ⟨a,t,lado == 1,q,pu,taxa⟩
  exigir (lado ≤ 1) s!"lado {d}"
  let some r := passo ⟨p,caixa,pos.getD a 0⟩ n | throw (IO.userError s!"preenchimento {d}")
  exigir (saldo == r.caixa && estoque == r.pos) s!"saldo {d}"
  pure {s with planos := planos.insert id r.plano, caixa := r.caixa, pos := pos.insert a r.pos, total := total + 1}

def historico (s : Estado) (d : Nat) (xs : List Nat) : IO Estado := do
  let caixa := s.caixa
  let pos := s.pos
  let total := s.total
  let [a,lado,q,pu,taxa,saldo,estoque] := xs | throw (IO.userError s!"colunas {d}")
  -- Negócio histórico sem compromisso observável. Confere o fluxo,
  -- a ordem, a cobertura e a posição em centésimos de título.
  exigir (q > 0 && pu > 0 && lado ≤ 1) s!"historico {d}"
  let paga := if lado == 1 then (q*pu+99)/100 + taxa else taxa
  let recebe := if lado == 1 then 0 else q*pu/100
  let anterior := pos.getD a 0
  exigir (caixa + recebe ≥ paga) s!"caixa negativo {d}"
  exigir (lado == 1 || q ≤ anterior) s!"venda {d}"
  let caixa := caixa + recebe - paga
  let novo := if lado == 1 then anterior + q else anterior - q
  exigir (saldo == caixa && estoque == novo) s!"saldo {d}"
  pure {s with pos := pos.insert a novo, total := total + 1, caixa}

def creditar (s : Estado) (d : Nat) (xs : List Nat) : IO Estado := do
  let caixa := s.caixa
  let [v] := xs | throw (IO.userError s!"colunas {d}")
  pure {s with caixa := caixa + v}

def ajuste (s : Estado) (d : Nat) (xs : List Nat) : IO Estado := do
  let pos := s.pos
  let [a,num,den] := xs | throw (IO.userError s!"colunas {d}")
  let antes := pos.getD a 0
  exigir (den > 0 && antes*num % den == 0) s!"ajuste {d}"
  pure {s with pos := pos.insert a (antes*num/den)}

def fechar (s : Estado) (d : Nat) (xs : List Nat) : IO Estado := do
  let caixa := s.caixa
  let [saldo] := xs | throw (IO.userError s!"colunas {d}")
  exigir (saldo == caixa) s!"fechamento {d}"
  pure s

def juros (s : Estado) (d : Nat) (xs : List Nat) : IO Estado := do
  let caixa := s.caixa
  let [taxa] := xs | throw (IO.userError s!"colunas {d}")
  pure {s with caixa := caixa + (caixa * taxa + 50000000) / 100000000}

def observar (s : Estado) (d : Nat) (xs : List Nat) : IO Estado := do
  let precos := s.precos
  let [tempo,v,pu] := xs | throw (IO.userError s!"colunas {d}")
  pure {s with precos := ⟨tempo,v,pu⟩ :: precos}

def congelar (s : Estado) (d : Nat) (xs : List Nat) : IO Estado := do
  let precos := s.precos
  let [corte,v,pu,verba,escala,lote,q] := xs | throw (IO.userError s!"colunas {d}")
  let some x := selecionar (ate corte precos) | throw (IO.userError "selecao")
  exigir (x.versao == v && x.pu == pu && pu > 0 && lote > 0 &&
    q == verba * escala / (pu*lote) * lote) "quantidade congelada"
  pure {s with precos := []}

def risco (s : Estado) (d : Nat) (xs : List Nat) : IO Estado := do
  let [exposto,nav,teto,excesso] := xs | throw (IO.userError s!"colunas {d}")
  exigir (excesso == (if exposto*10000 > nav*teto then 1 else 0)) s!"exposicao {d}"
  pure s

-- O desdobramento somente altera a unidade de um plano ainda não tentado.
def ajustarPlano (s : Estado) (d : Nat) (xs : List Nat) : IO Estado := do
  let [id,num,den] := xs | throw (IO.userError s!"colunas {d}")
  let some p := s.planos[id]? | throw (IO.userError s!"plano {d}")
  exigir (!p.porVerba && p.tentativa == 0 && num > 0 && den > 0) s!"ajuste de plano {d}"
  let novo := p.limite * num / (den * p.lote) * p.lote
  pure {s with planos := s.planos.insert id {p with limite := novo}}

def alocar (s : Estado) (d : Nat) (xs : List Nat) : IO Estado := do
  let [nav,exposto,maior,lote,preco,taxa,teto,limite,n] := xs | throw (IO.userError s!"colunas {d}")
  let p : Restricoes := ⟨s.caixa,nav,exposto,maior,lote,preco,taxa,teto,limite⟩
  exigir (lote > 0 && preco > 0 && teto ≤ 10000 && aceito p n) s!"lote maximo {d}"
  pure {s with caixa := s.caixa - (bruto p n + custo p n)}

def aplicar (s : Estado) (d op : Nat) (xs : List Nat) : IO Estado :=
  match op with
  | 0 => inicio s d xs
  | 1 => plano s d xs
  | 2 => tentar s d xs
  | 3 => liquidar s d xs
  | 4 => historico s d xs
  | 5 => creditar s d xs
  | 6 => ajuste s d xs
  | 7 => fechar s d xs
  | 8 => juros s d xs
  | 9 => observar s d xs
  | 10 => congelar s d xs
  | 11 => risco s d xs
  | 12 => ajustarPlano s d xs
  | 13 => alocar s d xs
  | _ => throw (IO.userError s!"formato {d}")

def conferir (arquivo : String) : IO Unit := do
  let dados ← IO.FS.lines arquivo
  let some ini := dados[0]?.bind (fun s => s.trim.toNat?)
    | throw (IO.userError "capital")
  let mut e : Estado := { caixa := ini }
  let mut data := 0
  let mut ordem := 0
  let mut registros := 0
  for linha in dados[1:] do
    let d :: idx :: op :: xs ← ler linha | throw (IO.userError "colunas")
    exigir ((d > data && idx == 1) || (d == data && idx == ordem+1)) s!"sequencia {d}"
    data := d
    ordem := idx
    registros := registros + 1
    e ← aplicar e d op xs
  exigir e.precos.isEmpty "selecao ausente"
  IO.println s!"ORDENS_OK {registros} {e.total} {e.caixa}"

end Ordens

def main (args : List String) : IO Unit := do
  let [arq] := args | throw (IO.userError "informe a trilha")
  Ordens.conferir arq
