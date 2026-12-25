import Std

/- Compras simuladas. O vetor mantém uma entrada por instrumento. Cada
   tentativa ativa bloqueia o orçamento que ainda não foi gasto. -/
namespace Execucao

structure Papel where
  grupo : Nat
  lote : Nat
  restante : Nat
  verba : Nat
  pos : Nat
  marca : Nat
  tentativa : Nat
  ativa : Bool
  deriving DecidableEq, Repr

structure Livro where
  papeis : List Papel
  caixa : Nat
  gasto : Nat
  taxas : Nat
  ganhos : Nat
  perdas : Nat
  negocios : List Nat
  seq : Nat
  tempo : Nat
  deriving DecidableEq, Repr

inductive Acao where
  | compra (tentativa negocio q pu : Nat)
  | cancelar (tentativa : Nat)
  | reenviar (tentativa : Nat)
  | marcar (pu : Nat)
  deriving DecidableEq, Repr

structure Evento where
  indice : Nat
  seq : Nat
  tempo : Nat
  acao : Acao
  deriving DecidableEq, Repr

def valor (p : Papel) := p.pos * p.marca
def posicoes (xs : List Papel) := (xs.map valor).sum
def nav (s : Livro) := s.caixa + posicoes s.papeis
def bloqueado (s : Livro) :=
  (s.papeis.map (fun p => if p.ativa then p.verba else 0)).sum
def exposicao (s : Livro) (g : Nat) :=
  posicoes (s.papeis.filter (fun p => p.grupo == g))
def limites (teto : Nat) (s : Livro) :=
  s.papeis.all fun p => decide (exposicao s p.grupo * 10000 ≤ nav s * teto)

structure Movimento where
  novo : Papel
  bruto : Nat
  taxa : Nat
  identificador : Nat
  verificarTeto : Bool

def negociar (tarifa : Nat) (p : Papel) (a : Acao) : Option Movimento :=
  match a with
  | .cancelar t =>
    if p.ativa && (t == p.tentativa) then
      some ⟨{p with ativa := false},0,0,0,false⟩ else none
  | .reenviar t =>
    if !p.ativa && decide (p.restante > 0 ∧ p.verba > 0 ∧ t = p.tentativa + 1) then
      some ⟨{p with ativa := true, tentativa := t},0,0,0,true⟩ else none
  | .marcar pu =>
    if pu > 0 then some ⟨{p with marca := pu},0,0,0,false⟩ else none
  | .compra t n q pu =>
    let b := q * pu
    let f := (b * tarifa + 5000) / 10000
    if p.ativa && decide (t = p.tentativa ∧ n > 0 ∧ pu > 0 ∧ p.lote > 0 ∧
        q > 0 ∧ q ≤ p.restante ∧ q % p.lote = 0 ∧ b + f ≤ p.verba) then
      some ⟨{p with restante := p.restante - q, verba := p.verba - (b+f),
                     pos := p.pos + q, ativa := decide (q < p.restante)}, b, f, n, true⟩
    else none

def lancar (s : Livro) (e : Evento) (p : Papel) (m : Movimento) : Livro :=
  let antes := valor p + m.bruto
  let depois := valor m.novo
  { papeis := s.papeis.set e.indice m.novo
    caixa := s.caixa - (m.bruto + m.taxa)
    gasto := s.gasto + (m.bruto + m.taxa)
    taxas := s.taxas + m.taxa
    ganhos := s.ganhos + (depois - antes)
    perdas := s.perdas + (antes - depois)
    negocios := if m.identificador == 0 then s.negocios else m.identificador :: s.negocios
    seq := e.seq
    tempo := e.tempo }

def aceitar (teto : Nat) (s : Livro) (e : Evento) (p : Papel) (m : Movimento) : Bool :=
  let t := lancar s e p m
  decide (e.seq = s.seq + 1 ∧ s.tempo ≤ e.tempo ∧ m.bruto + m.taxa ≤ s.caixa ∧
          bloqueado t ≤ t.caixa ∧ (m.identificador = 0 ∨ m.identificador ∉ s.negocios) ∧
          (m.verificarTeto = true → limites teto t = true))

def passo (teto tarifa : Nat) (s : Livro) (e : Evento) : Option Livro := do
  let p ← s.papeis[e.indice]?
  let m ← negociar tarifa p e.acao
  if aceitar teto s e p m then some (lancar s e p m) else none

theorem valor_troca (xs : List Papel) (i : Nat) (p q : Papel) (h : xs[i]? = some p) :
    posicoes (xs.set i q) + valor p = posicoes xs + valor q := by
  induction xs generalizing i with
  | nil => simp at h
  | cons a xs ih =>
    cases i with
    | zero =>
      simp at h
      subst p
      simp [posicoes]
      omega
    | succ n =>
      have hx := ih n (by simpa using h)
      simp [posicoes] at hx ⊢
      omega

theorem compra_vinculada (tarifa : Nat) (p : Papel) (t n q pu : Nat) (m : Movimento)
    (h : negociar tarifa p (.compra t n q pu) = some m) :
    p.ativa = true ∧ t = p.tentativa ∧ m.novo.restante + q = p.restante ∧
    m.novo.verba + (m.bruto + m.taxa) = p.verba ∧ m.novo.pos = p.pos + q := by
  simp only [negociar] at h
  split at h
  · rename_i ha
    simp only [Bool.and_eq_true, decide_eq_true_eq] at ha
    cases h
    refine ⟨ha.1, ha.2.1, ?_, ?_, rfl⟩ <;> simp only <;> omega
  · contradiction

theorem cancelamento_vinculado (tarifa : Nat) (p : Papel) (t : Nat) (m : Movimento)
    (h : negociar tarifa p (.cancelar t) = some m) :
    p.ativa = true ∧ t = p.tentativa ∧ m.novo = {p with ativa := false} ∧
    m.bruto = 0 ∧ m.taxa = 0 := by
  simp [negociar] at h
  obtain ⟨⟨ha, ht⟩, rfl⟩ := h
  exact ⟨ha,ht,rfl,rfl,rfl⟩

theorem reenvio_residual (tarifa : Nat) (p : Papel) (t : Nat) (m : Movimento)
    (h : negociar tarifa p (.reenviar t) = some m) :
    p.ativa = false ∧ t = p.tentativa + 1 ∧
    m.novo = {p with ativa := true, tentativa := t} ∧ m.bruto = 0 ∧ m.taxa = 0 := by
  simp [negociar] at h
  obtain ⟨⟨ha, _, _, ht⟩, rfl⟩ := h
  exact ⟨ha,ht,rfl,rfl,rfl⟩

def preserva (s t : Livro) : Prop :=
  bloqueado t ≤ t.caixa ∧ t.caixa + t.gasto = s.caixa + s.gasto ∧
  nav t + t.taxas + t.perdas + s.ganhos = nav s + s.taxas + s.perdas + t.ganhos

theorem conservacao_passo (teto tarifa : Nat) (s t : Livro) (e : Evento)
    (h : passo teto tarifa s e = some t) : preserva s t := by
  cases hp : s.papeis[e.indice]? with
  | none => simp [passo, hp] at h
  | some p =>
    cases hm : negociar tarifa p e.acao with
    | none => simp [passo, hp, hm] at h
    | some m =>
      simp [passo, hp, hm] at h
      obtain ⟨ha, rfl⟩ := h
      simp only [aceitar, decide_eq_true_eq] at ha
      have hc := ha.2.2.1
      have hv := valor_troca s.papeis e.indice p m.novo hp
      refine ⟨ha.2.2.2.1, ?_, ?_⟩ <;> simp only [nav, lancar] <;> omega

def executar (teto tarifa : Nat) (s : Livro) : List Evento → Option Livro
  | [] => some s
  | e :: es => (passo teto tarifa s e).bind fun t => executar teto tarifa t es

theorem conservacao_prefixo (teto tarifa : Nat) (s fim : Livro) (xs ys : List Evento)
    (ini : bloqueado s ≤ s.caixa)
    (h : executar teto tarifa s (xs ++ ys) = some fim) :
    ∃ t, executar teto tarifa s xs = some t ∧ executar teto tarifa t ys = some fim ∧ preserva s t := by
  induction xs generalizing s with
  | nil => exact ⟨s,rfl,h,ini,rfl,rfl⟩
  | cons e xs ih =>
    simp only [List.cons_append, executar] at h
    cases he : passo teto tarifa s e with
    | none => simp [he] at h
    | some u =>
      simp [he] at h
      obtain ⟨hu,hc,hv⟩ := conservacao_passo teto tarifa s u e he
      obtain ⟨t,ht,hf,hb,hct,hvt⟩ := ih u hu h
      exact ⟨t,by simp [executar,he,ht],hf,hb,hct.trans hc,by omega⟩

/- Regra diária. A quantidade é escolhida no corte incluindo o
   deslizamento previsto e a tarifa em centavos. -/
def precoCompra (pu desl : Nat) := (pu * (10000 + desl) + 5000) / 10000

def desembolso (q pu tarifa : Nat) :=
  q * pu + (q * pu * tarifa + 5000) / 10000

def cabeNoAlvo (q lote pu tarifa verba : Nat) : Prop :=
  0 < lote ∧ q % lote = 0 ∧ desembolso q pu tarifa ≤ verba ∧
    verba < desembolso (q+lote) pu tarifa

instance (q lote pu tarifa verba : Nat) : Decidable (cabeNoAlvo q lote pu tarifa verba) := by
  unfold cabeNoAlvo
  infer_instance

theorem custo_monotono (q r pu tarifa : Nat) (h : q ≤ r) :
    desembolso q pu tarifa ≤ desembolso r pu tarifa := by
  have h1 := Nat.mul_le_mul_right pu h
  have h2 := Nat.mul_le_mul_right tarifa h1
  unfold desembolso
  omega

theorem lote_diario_maximo (q lote pu tarifa verba r : Nat)
    (h : cabeNoAlvo q lote pu tarifa verba)
    (hr : r % lote = 0) (hc : desembolso r pu tarifa ≤ verba) : r ≤ q := by
  apply Nat.le_of_not_gt
  intro hqr
  have hmod := h.2.1
  have hq : lote * (q / lote) = q := by
    have := Nat.mod_add_div q lote
    omega
  have hrr : lote * (r / lote) = r := by
    have := Nat.mod_add_div r lote
    omega
  have hd : q / lote < r / lote := by
    apply Nat.lt_of_not_ge
    intro hh
    have := Nat.mul_le_mul_left lote hh
    omega
  have hs := Nat.mul_le_mul_left lote (Nat.succ_le_of_lt hd)
  rw [Nat.mul_succ, hq, hrr] at hs
  exact Nat.not_le_of_lt h.2.2.2 (Nat.le_trans (custo_monotono _ _ pu tarifa hs) hc)

#print axioms custo_monotono
#print axioms lote_diario_maximo
#print axioms valor_troca
#print axioms compra_vinculada
#print axioms cancelamento_vinculado
#print axioms reenvio_residual
#print axioms conservacao_passo
#print axioms conservacao_prefixo
end Execucao
