"use client";

import { useState } from "react";
import { TextField } from "../ui";
import { Botao, Campo, ErroBox } from "./comum";
import { useEmpresas, type Empresa } from "./cadastro";
import { cnpjValido, formatarCnpj, limparCnpj, somenteDigitos } from "./formatos";

const SELECT = "field w-full rounded-lg bg-white text-ink-900 text-[13.5px] font-semibold py-2 pl-3 hairline-strong focus:outline-none focus:ring-2 focus:ring-brand-400/40 transition";

const contasComReduzido = (n: number) => `${n} ${n === 1 ? "conta" : "contas"} com código reduzido`;

/* Aviso quando o cadastro de empresas não está disponível (carregando, tabelas ausentes ou erro). Nada aparece quando está tudo certo. */
export function AvisoEstadoEmpresas() {
  const { estado, erro, tentarDeNovo } = useEmpresas();
  if (estado === "ok") return null;
  if (estado === "carregando") return <div className="text-[13px] text-ink-500">Carregando as empresas…</div>;
  if (estado === "sem_tabelas") {
    return (
      <div className="rounded-2xl bg-amber-50 border border-amber-200 px-6 py-5 text-[13px] text-amber-900 leading-relaxed">
        <div className="font-semibold">O cadastro de empresas ainda não foi criado no banco de dados.</div>
        <p className="mt-1">Isso é feito uma única vez, por quem administra o Supabase do sistema:</p>
        <ol className="list-decimal pl-5 mt-2 space-y-1">
          <li>Abra o projeto no Supabase e entre em <b>SQL Editor</b>, depois em <b>New query</b>.</li>
          <li>
            Cole todo o conteúdo do arquivo{" "}
            <code className="font-mono text-[12px] bg-amber-100/70 rounded px-1">frontend/supabase-migration-contador-empresas.sql</code>{" "}
            (está no repositório do sistema) e clique em <b>Run</b>.
          </li>
          <li>Volte aqui e clique em <b>Verificar de novo</b>.</li>
        </ol>
        <div className="mt-3"><Botao onClick={tentarDeNovo}>Verificar de novo</Botao></div>
      </div>
    );
  }
  return (
    <div className="space-y-3">
      <ErroBox msg={erro ?? "Não foi possível carregar as empresas."} />
      <Botao onClick={tentarDeNovo}>Tentar de novo</Botao>
    </div>
  );
}

/* Escolha da empresa ativa, no topo do módulo: o plano de contas e o Código Matriz/Filial vêm dela. */
export function SeletorEmpresa() {
  const { estado, empresas, empresa, selecionar, navegar, mapa, planoCarregando } = useEmpresas();
  const comReduzido = Object.values(mapa).filter((c) => c.reduzido).length;
  const link = "text-[12.5px] font-semibold text-brand-700 hover:text-brand-800 underline underline-offset-2 text-left";

  return (
    <div className="rounded-xl bg-white hairline-strong px-4 py-3 w-full sm:w-[310px] shrink-0">
      <div className="text-[10.5px] uppercase tracking-[0.08em] text-ink-500 font-semibold mb-1.5">Empresa ativa</div>
      {estado === "carregando" ? (
        <div className="text-[12.5px] text-ink-400">Carregando…</div>
      ) : estado !== "ok" ? (
        <button type="button" onClick={() => navegar("empresas")} className="text-[12.5px] font-semibold text-amber-700 underline underline-offset-2 text-left">
          Cadastro indisponível: ver o que falta
        </button>
      ) : empresas.length === 0 ? (
        <button type="button" onClick={() => navegar("empresas")} className={link}>
          Nenhuma empresa cadastrada. Cadastrar a primeira
        </button>
      ) : (
        <>
          <select
            value={empresa?.id ?? ""} onChange={(e) => selecionar(e.target.value || null)}
            aria-label="Empresa ativa" className={SELECT}
          >
            <option value="">Selecione a empresa…</option>
            {empresas.map((e) => <option key={e.id} value={e.id}>{e.nome}</option>)}
          </select>
          {empresa ? (
            <div className="text-[11.5px] text-ink-500 mt-1.5 leading-snug tab-num">
              {empresa.codigo_matriz_filial
                ? <>Matriz/Filial {empresa.codigo_matriz_filial}</>
                : <span className="text-amber-700 font-medium">Sem Código Matriz/Filial</span>}
              {" · "}
              {planoCarregando ? "carregando o plano…" : contasComReduzido(comReduzido)}
            </div>
          ) : (
            <div className="text-[11.5px] text-ink-400 mt-1.5 leading-snug">Escolha a empresa cujo plano de contas será usado.</div>
          )}
        </>
      )}
    </div>
  );
}

/* Seção Empresas: cadastro (nome, CNPJ e Código Matriz/Filial) e escolha da empresa ativa. */
export default function Empresas() {
  const { estado, empresas, empresa, selecionar, criar, atualizar, excluir, navegar, mapa, planoCarregando } = useEmpresas();
  const [editandoId, setEditandoId] = useState<string | null>(null);
  const [nome, setNome] = useState("");
  const [cnpj, setCnpj] = useState("");
  const [matriz, setMatriz] = useState("");
  const [erroForm, setErroForm] = useState<string | null>(null);
  const [aviso, setAviso] = useState<{ texto: string; irParaPlano: boolean } | null>(null);
  const [salvando, setSalvando] = useState(false);
  const [erroLista, setErroLista] = useState<string | null>(null);
  const [ocupadoId, setOcupadoId] = useState<string | null>(null);

  if (estado !== "ok") return <div className="mt-6"><AvisoEstadoEmpresas /></div>;

  const limparForm = () => {
    setEditandoId(null);
    setNome("");
    setCnpj("");
    setMatriz("");
    setErroForm(null);
  };

  const editar = (e: Empresa) => {
    setEditandoId(e.id);
    setNome(e.nome);
    setCnpj(formatarCnpj(e.cnpj));
    setMatriz(e.codigo_matriz_filial);
    setErroForm(null);
    setAviso(null);
  };

  const enviar = async () => {
    setAviso(null);
    const nomeLimpo = nome.trim();
    const cnpjLimpo = limparCnpj(cnpj);
    const filial = somenteDigitos(matriz);
    if (!nomeLimpo) return setErroForm("Informe o nome da empresa.");
    if (cnpjLimpo && !cnpjValido(cnpjLimpo)) {
      return setErroForm("O CNPJ informado é inválido. Confira os dígitos ou deixe o campo em branco.");
    }
    if (!filial) {
      return setErroForm("Informe o Código Matriz/Filial: é ele que vai na última coluna do arquivo da Domínio.");
    }
    setErroForm(null);
    setSalvando(true);
    try {
      const dados = { nome: nomeLimpo, cnpj: cnpjLimpo, codigo_matriz_filial: filial };
      if (editandoId) {
        await atualizar(editandoId, dados);
        setAviso({ texto: "Alterações salvas.", irParaPlano: false });
      } else {
        await criar(dados);
        setAviso({ texto: "Empresa cadastrada e selecionada. Agora monte o plano de contas dela.", irParaPlano: true });
      }
      limparForm();
    } catch (e) {
      setErroForm(e instanceof Error ? e.message : "Não foi possível salvar a empresa.");
    } finally {
      setSalvando(false);
    }
  };

  const remover = async (e: Empresa) => {
    if (!window.confirm(`Excluir a empresa "${e.nome}" e todo o plano de contas dela? Esta ação não pode ser desfeita.`)) return;
    setErroLista(null);
    setAviso(null);
    setOcupadoId(e.id);
    try {
      await excluir(e.id);
      if (editandoId === e.id) limparForm();
    } catch (err) {
      setErroLista(err instanceof Error ? err.message : "Não foi possível excluir a empresa.");
    } finally {
      setOcupadoId(null);
    }
  };

  const comReduzido = Object.values(mapa).filter((c) => c.reduzido).length;

  return (
    <div className="mt-6">
      <p className="text-[12.5px] text-ink-500 leading-snug max-w-3xl">
        Cada empresa tem o seu próprio plano de contas. Cadastre aqui as empresas atendidas, monte o plano de cada uma na seção
        Plano de contas e, ao exportar os lançamentos para a Domínio, escolha a empresa: o arquivo sai com os códigos reduzidos
        dela e com o Código Matriz/Filial do cadastro. Os dados ficam salvos no sistema e valem para todos os usuários com
        acesso ao módulo Contador.
      </p>

      <div className="grid lg:grid-cols-[400px_1fr] gap-6 mt-6">
        <aside className="rounded-2xl bg-white hairline-strong p-6 lg:p-7 self-start">
          <div className="text-[11px] uppercase tracking-[0.10em] text-brand-500 font-semibold">{editandoId ? "Edição" : "Cadastro"}</div>
          <h2 className="font-display text-[20px] font-bold text-ink-900 mt-0.5 leading-tight">
            {editandoId ? "Editar empresa" : "Nova empresa"}
          </h2>

          <form className="mt-5" noValidate onSubmit={(ev) => { ev.preventDefault(); void enviar(); }}>
            <Campo rotulo="Nome da empresa">
              <TextField value={nome} onChange={setNome} maxLength={200} placeholder="Razão social ou nome de uso" autoComplete="off" />
            </Campo>
            <Campo rotulo="CNPJ (opcional)" dica="Só identifica a empresa no cadastro. Aceita o CNPJ numérico e o alfanumérico.">
              <TextField value={cnpj} onChange={(v) => setCnpj(formatarCnpj(v))} placeholder="00.000.000/0000-00" autoComplete="off" />
            </Campo>
            <Campo
              rotulo="Código Matriz/Filial"
              dica="Número da empresa (matriz ou filial) na Domínio. Ele sai, igual, na última coluna do arquivo de lançamentos."
            >
              <TextField
                value={matriz} onChange={(v) => setMatriz(somenteDigitos(v).slice(0, 10))}
                inputMode="numeric" placeholder="ex.: 31" autoComplete="off"
              />
            </Campo>

            {erroForm && (
              <div role="alert" className="rounded-lg bg-red-50 border border-red-200 px-3 py-2 text-[12.5px] text-red-700 mb-4 leading-snug">
                {erroForm}
              </div>
            )}

            <div className="flex flex-wrap gap-2">
              <Botao variante="primario" type="submit" disabled={salvando}>
                {salvando ? "Salvando…" : editandoId ? "Salvar alterações" : "Cadastrar empresa"}
              </Botao>
              {editandoId && <Botao onClick={limparForm} disabled={salvando}>Cancelar</Botao>}
            </div>
          </form>
        </aside>

        <section aria-label="Empresas cadastradas">
          <h3 className="font-display text-[17px] font-bold text-ink-900 mb-3">
            Empresas cadastradas <span className="text-ink-400 font-medium text-[14px]">({empresas.length})</span>
          </h3>

          {aviso && (
            <div role="status" className="rounded-xl bg-emerald-50 border border-emerald-200 px-4 py-3 text-[12.5px] text-emerald-800 mb-3 flex flex-wrap items-center justify-between gap-3">
              <span>{aviso.texto}</span>
              {aviso.irParaPlano && <Botao onClick={() => navegar("plano")}>Montar o plano de contas</Botao>}
            </div>
          )}
          {erroLista && <div className="mb-3"><ErroBox msg={erroLista} /></div>}

          {empresas.length === 0 ? (
            <div className="rounded-2xl bg-white hairline px-6 py-14 text-center text-[13.5px] text-ink-500 leading-snug">
              Nenhuma empresa cadastrada ainda. Preencha o formulário ao lado para cadastrar a primeira.
            </div>
          ) : (
            <ul className="space-y-3">
              {empresas.map((e) => {
                const ativa = empresa?.id === e.id;
                const ocupada = ocupadoId === e.id;
                return (
                  <li key={e.id} className={`rounded-2xl border p-5 transition ${ativa ? "bg-brand-50/50 border-brand-300" : "bg-white border-ink-200"}`}>
                    <div className="flex flex-wrap items-start justify-between gap-3">
                      <div className="min-w-0">
                        <div className="flex items-center gap-2 flex-wrap">
                          <span className="font-display text-[16px] font-bold text-ink-900 break-words">{e.nome}</span>
                          {ativa && (
                            <span className="text-[10px] uppercase tracking-[0.06em] font-semibold text-brand-700 bg-brand-100 rounded-full px-2 py-0.5">Em uso</span>
                          )}
                        </div>
                        <div className="text-[12.5px] text-ink-500 mt-1 tab-num">
                          {e.cnpj ? `CNPJ ${formatarCnpj(e.cnpj)}` : "CNPJ não informado"}
                          {" · "}
                          {e.codigo_matriz_filial
                            ? `Matriz/Filial ${e.codigo_matriz_filial}`
                            : <span className="text-amber-700 font-medium">Matriz/Filial não informado: edite o cadastro</span>}
                        </div>
                        {ativa && (
                          <div className="text-[12px] text-ink-500 mt-1">
                            {planoCarregando ? "Carregando o plano de contas…" : `Plano de contas: ${contasComReduzido(comReduzido)}`}
                          </div>
                        )}
                      </div>
                      <div className="flex items-center gap-1.5 flex-wrap justify-end">
                        {ativa
                          ? <Botao onClick={() => navegar("plano")}>Plano de contas</Botao>
                          : <Botao onClick={() => selecionar(e.id)} disabled={ocupada}>Usar esta empresa</Botao>}
                        <Botao variante="fantasma" onClick={() => editar(e)} disabled={ocupada}>Editar</Botao>
                        <button
                          type="button" onClick={() => void remover(e)} disabled={ocupada}
                          className="px-2 py-1 rounded-lg text-[12.5px] font-semibold text-red-600 hover:text-red-700 disabled:opacity-40 transition"
                        >
                          Excluir
                        </button>
                      </div>
                    </div>
                  </li>
                );
              })}
            </ul>
          )}
        </section>
      </div>
    </div>
  );
}
