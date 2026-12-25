import Std

/- Compromissos simulados de compra para um instrumento. Instantes UTC em
   microssegundos e valores em centavos. O identificador da observação e
   os vínculos com a fonte são conferidos pelo adaptador. -/
namespace Mandato

structure Versao where
  instante : Nat
  numero : Nat
  pu : Nat
  deriving DecidableEq, Repr

def noCorte (c : Nat) (xs : List Versao) :=
  xs.filter (fun x => decide (x.instante ≤ c))

def antes (x y : Versao) : Bool :=
  decide (x.instante < y.instante ∨ (x.instante = y.instante ∧ x.numero ≤ y.numero))

def ultima : Option Versao → List Versao → Option Versao
  | z, [] => z
  | z, x :: xs =>
    if decide (x.pu > 0) && (match z with
      | none => decide (x.numero = 1)
      | some a => decide (a.numero < x.numero))
    then ultima (some x) xs else none

def inserir (x : Versao) : List Versao → List Versao
  | [] => [x]
  | y :: ys => if antes x y then x :: y :: ys else y :: inserir x ys

def selecionar (c : Nat) (xs : List Versao) :=
  ultima none ((noCorte c xs).foldr inserir [])

theorem insercao_futura (c : Nat) (a b ys : List Versao)
    (futuro : ∀ x ∈ ys, c < x.instante) :
    noCorte c (a ++ ys ++ b) = noCorte c (a ++ b) := by
  have h : noCorte c ys = [] := by
    clear a b
    induction ys with
    | nil => rfl
    | cons y ys ih =>
      have hy := futuro y (by simp)
      have ht := ih (fun z hz => futuro z (by simp [hz]))
      simp [noCorte, List.filter, Nat.not_le.mpr hy] at ht ⊢
      exact ht
  unfold noCorte at *
  simp [List.filter_append, h]

-- A nova informação pode aparecer entre versões antigas.
theorem congelado {α : Type} (decidir : Option Versao → α) (c : Nat)
    (a b ys : List Versao) (futuro : ∀ x ∈ ys, c < x.instante) :
    decidir (selecionar c (a ++ ys ++ b)) = decidir (selecionar c (a ++ b)) := by
  unfold selecionar
  rw [insercao_futura c a b ys futuro]

inductive Limite where
  | quantidade (q : Nat)
  | orcamento (cent : Nat)
  deriving Repr, DecidableEq

structure Plano where
  id : Nat
  ativo : Nat
  unidade : Nat
  lote : Nat
  limite : Limite
  deriving Repr, DecidableEq

structure Estado where
  caixa : Nat
  posicao : Nat
  quantidade : Nat
  gasto : Nat
  derivadoDe : Nat
  deriving Repr, DecidableEq

structure Negocio where
  plano : Nat
  ativo : Nat
  tentativa : Nat
  q : Nat
  pu : Nat
  taxa : Nat
  deriving Repr, DecidableEq

def bruto (p : Plano) (n : Negocio) :=
  (n.q * n.pu + p.unidade - 1) / p.unidade

def custo (p : Plano) (n : Negocio) := bruto p n + n.taxa

def dentro (p : Plano) (s : Estado) : Bool :=
  match p.limite with
  | .quantidade q => decide (s.quantidade ≤ q)
  | .orcamento v => decide (s.gasto ≤ v)

def apos (p : Plano) (s : Estado) (n : Negocio) : Estado :=
  ⟨s.caixa - custo p n, s.posicao + bruto p n, s.quantidade + n.q, s.gasto + custo p n, s.derivadoDe⟩

def ok (p : Plano) (s : Estado) (n : Negocio) : Bool :=
  decide (n.plano = p.id ∧ n.ativo = p.ativo ∧
          s.derivadoDe > 0 ∧ n.tentativa = s.derivadoDe ∧
          p.unidade > 0 ∧ p.lote > 0 ∧ n.pu > 0 ∧ n.q > 0 ∧
          n.q % p.lote = 0 ∧ custo p n ≤ s.caixa) && dentro p (apos p s n)

def executar (p : Plano) (s : Estado) (n : Negocio) :=
  if ok p s n then some (apos p s n) else none

theorem vinculo (p : Plano) (s t : Estado) (n : Negocio)
    (h : executar p s n = some t) :
    n.plano = p.id ∧ n.ativo = p.ativo ∧ s.derivadoDe > 0 ∧ n.tentativa = s.derivadoDe := by
  unfold executar at h
  split at h
  · rename_i ho
    simp [ok] at ho
    exact ⟨ho.1.1, ho.1.2.1, ho.1.2.2.1, ho.1.2.2.2.1⟩
  · contradiction

theorem conservacao (p : Plano) (s t : Estado) (n : Negocio)
    (h : executar p s n = some t) :
    t.caixa + custo p n = s.caixa ∧ t.posicao = s.posicao + bruto p n ∧
    t.quantidade = s.quantidade + n.q ∧ t.gasto = s.gasto + custo p n ∧
    dentro p t = true := by
  unfold executar at h
  split at h
  · rename_i ho
    cases h
    simp [ok] at ho
    refine ⟨?_, rfl, rfl, rfl, ho.2⟩
    simp only [apos]
    exact Nat.sub_add_cancel ho.1.2.2.2.2.2.2.2.2.2
  · contradiction

def loteInteiro (p : Plano) (s : Estado) : List Negocio → Option Estado
  | [] => some s
  | n :: ns => (executar p s n).bind fun t => loteInteiro p t ns

theorem limite_acumulado (p : Plano) (s t : Estado) (xs : List Negocio)
    (ini : dentro p s = true) (h : loteInteiro p s xs = some t) :
    dentro p t = true ∧ t.caixa + t.gasto = s.caixa + s.gasto := by
  induction xs generalizing s with
  | nil =>
    simp [loteInteiro] at h
    exact ⟨h ▸ ini, by rw [h]⟩
  | cons n ns ih =>
    simp only [loteInteiro] at h
    cases e : executar p s n with
    | none => simp [e] at h
    | some u =>
      simp [e] at h
      obtain ⟨hc, _, _, hg, hd⟩ := conservacao p s u n e
      obtain ⟨h1, h2⟩ := ih u hd h
      exact ⟨h1, by omega⟩

#print axioms insercao_futura
#print axioms congelado
#print axioms vinculo
#print axioms conservacao
#print axioms limite_acumulado

/- Uma sequência bem-sucedida também contém uma execução válida para
   cada prefixo, incluindo a sequência vazia e o próprio lote. -/
theorem prefixo_valido (p : Plano) (s fim : Estado) (xs ys : List Negocio)
    (inicial : dentro p s = true) (h : loteInteiro p s (xs ++ ys) = some fim) :
    ∃ t, loteInteiro p s xs = some t ∧ loteInteiro p t ys = some fim ∧
      dentro p t = true ∧ t.caixa + t.gasto = s.caixa + s.gasto := by
  induction xs generalizing s with
  | nil => exact ⟨s,rfl,h,inicial,rfl⟩
  | cons n xs ih =>
    simp only [List.cons_append, loteInteiro] at h
    cases e : executar p s n with
    | none => simp [e] at h
    | some u =>
      simp [e] at h
      obtain ⟨hc, _, _, hg, hd⟩ := conservacao p s u n e
      obtain ⟨t, ht, hf, ok, eq⟩ := ih u hd h
      exact ⟨t, by simp [loteInteiro,e,ht], hf, ok, by omega⟩

/- Vários pedidos em uma fila pré-negociação. Cada grupo ocupa um índice
   do vetor de exposições. Agrupamento e cadastro são premissas externas. -/
structure Carteira where
  caixa : Nat
  nav : Nat
  exposicao : List Nat
  gasto : Nat
  taxas : Nat
  deriving Repr, DecidableEq

structure Pedido where
  grupo : Nat
  pu : Nat
  lote : Nat
  desejada : Nat
  aceita : Nat
  deriving Repr, DecidableEq

def enquadrada (teto : Nat) (s : Carteira) : Bool :=
  decide (s.caixa + s.exposicao.sum ≤ s.nav) &&
  s.exposicao.all (fun valor => decide (valor * 10000 ≤ teto * s.nav))

def tarifa (taxa : Nat) (x : Pedido) (q : Nat) := (q * x.pu * taxa + 5000) / 10000

def debitado (taxa : Nat) (x : Pedido) (q : Nat) := q * x.pu + tarifa taxa x q

def simular (taxa : Nat) (s : Carteira) (x : Pedido) (q : Nat) : Carteira :=
  let ant := s.exposicao[x.grupo]?.getD 0
  ⟨s.caixa - debitado taxa x q, s.nav - tarifa taxa x q,
   s.exposicao.set x.grupo (ant + q * x.pu), s.gasto + debitado taxa x q,
   s.taxas + tarifa taxa x q⟩

def cabe (teto taxa : Nat) (s : Carteira) (x : Pedido) (q : Nat) : Bool :=
  decide (q ≤ x.desejada ∧ debitado taxa x q ≤ s.caixa ∧ tarifa taxa x q ≤ s.nav) &&
  enquadrada teto (simular taxa s x q)

def reservar (teto taxa : Nat) (s : Carteira) (x : Pedido) : Option Carteira :=
  if decide (x.grupo < s.exposicao.length ∧ x.pu > 0 ∧ x.lote > 0 ∧
             x.desejada > 0 ∧ x.aceita % x.lote = 0) &&
      cabe teto taxa s x x.aceita && !(cabe teto taxa s x (x.aceita+x.lote)) then
    some (simular taxa s x x.aceita)
  else none

theorem reserva_coberta (teto taxa : Nat) (s t : Carteira) (x : Pedido)
    (h : reservar teto taxa s x = some t) :
    enquadrada teto t = true ∧ t.caixa + t.gasto = s.caixa + s.gasto ∧
    t.nav + t.taxas = s.nav + s.taxas ∧ x.aceita ≤ x.desejada ∧
    x.aceita % x.lote = 0 ∧ cabe teto taxa s x (x.aceita+x.lote) = false := by
  unfold reservar at h
  split at h
  · rename_i ok
    cases h
    simp only [Bool.and_eq_true, decide_eq_true_eq, Bool.not_eq_true'] at ok
    have fits := ok.1.2
    simp only [cabe, Bool.and_eq_true, decide_eq_true_eq] at fits
    refine ⟨fits.2, ?_, ?_, fits.1.1, ok.1.1.2.2.2.2, ok.2⟩
    · simp only [simular]; omega
    · simp only [simular]; omega
  · contradiction

def fila (teto taxa : Nat) (s : Carteira) : List Pedido → Option Carteira
  | [] => some s
  | x :: xs => (reservar teto taxa s x).bind fun t => fila teto taxa t xs

theorem prefixo_reservas (teto taxa : Nat) (s fim : Carteira) (xs ys : List Pedido)
    (ini : enquadrada teto s = true) (h : fila teto taxa s (xs ++ ys) = some fim) :
    ∃ t, fila teto taxa s xs = some t ∧ fila teto taxa t ys = some fim ∧
      enquadrada teto t = true ∧ t.caixa + t.gasto = s.caixa + s.gasto ∧
      t.nav + t.taxas = s.nav + s.taxas := by
  induction xs generalizing s with
  | nil => exact ⟨s,rfl,h,ini,rfl,rfl⟩
  | cons x xs ih =>
    simp only [List.cons_append, fila] at h
    cases e : reservar teto taxa s x with
    | none => simp [e] at h
    | some u =>
      simp [e] at h
      obtain ⟨hu, hc, ht, _⟩ := reserva_coberta teto taxa s u x e
      obtain ⟨t, hy, hf, ok, eq, ea⟩ := ih u hu h
      exact ⟨t, by simp [fila,e,hy], hf, ok, eq.trans hc, ea.trans ht⟩

#print axioms prefixo_valido
#print axioms reserva_coberta
#print axioms prefixo_reservas

end Mandato
