"use client";

import { useState } from "react";
import { usePlano, type MapaContas } from "./cadastro";
import { Avisos, Botao, Cartao, ErroBox, TipoContaChip, baixarArquivo, useCatalogo } from "./comum";
import { AvisoEstadoEmpresas } from "./Empresas";
import { slug, somenteDigitos } from "./formatos";
import { rotuloTipoConta } from "./tipoConta";
import type { Catalogo, ContaCatalogo } from "./tipos";

const CAMPO = "w-full rounded-lg bg-white text-ink-900 text-[13px] font-medium py-1.5 px-2.5 hairline-strong focus:outline-none focus:ring-2 focus:ring-brand-400/40 transition";

function csvPlano(cat: Catalogo, mapa: MapaContas): string {
  const aspas = (s: string) => `"${s.replace(/"/g, '""')}"`;
  const cab = ["Conta padrão", "Tipo da conta", "Natureza", "Grupo", "Código reduzido", "Classificação no seu plano", "Nome no seu plano"].join(";");
  const corpo = cat.contas.map((c) =>
    [
      aspas(c.nome), aspas(rotuloTipoConta(c.tipo)), c.natureza, aspas(c.grupo),
      aspas(mapa[c.chave]?.reduzido ?? ""), aspas(mapa[c.chave]?.codigo ?? ""), aspas(mapa[c.chave]?.nome ?? ""),
    ].join(";"));
  return [cab, ...corpo].join("\r\n");
}

export default function PlanoContas() {
  const { cat, erro } = useCatalogo();
  const {
    estado, empresa, navegar, mapa, definir, substituir, limpar, planoCarregando, planoErro, tentarDeNovo,
    gravacao, erroGravacao, salvarAgora,
  } = usePlano();
  const [verAns, setVerAns] = useState(false);

  if (estado !== "ok") return <div className="mt-6"><AvisoEstadoEmpresas /></div>;
  if (erro) return <div className="mt-6"><ErroBox msg={erro} /></div>;
  if (!cat) return <div className="mt-6 text-[13px] text-ink-500">Carregando o catálogo de contas…</div>;

  if (!empresa) {
    return (
      <div className="mt-6 rounded-2xl bg-white hairline-strong p-8 lg:p-10 text-center">
        <div className="text-[11px] uppercase tracking-[0.10em] text-brand-500 font-semibold">Mapeamento</div>
        <h2 className="font-display text-[20px] font-bold text-ink-900 mt-0.5 leading-tight">Plano de contas</h2>
        <p className="text-[13px] text-ink-500 mt-2 leading-snug max-w-lg mx-auto">
          Cada empresa tem o seu próprio plano de contas. Escolha a empresa ativa no alto da página, ou cadastre uma, para montar o plano dela.
        </p>
        <div className="mt-5"><Botao variante="primario" onClick={() => navegar("empresas")}>Ir para o cadastro de empresas</Botao></div>
      </div>
    );
  }

  if (planoErro) {
    return (
      <div className="mt-6 space-y-3">
        <ErroBox msg={planoErro} />
        <Botao onClick={tentarDeNovo}>Tentar de novo</Botao>
      </div>
    );
  }
  if (planoCarregando) return <div className="mt-6 text-[13px] text-ink-500">Carregando o plano de contas de {empresa.nome}…</div>;

  const comReduzido = cat.contas.filter((c) => mapa[c.chave]?.reduzido).length;
  const grupos: { titulo: string; contas: ContaCatalogo[] }[] = [];
  for (const c of cat.contas) {
    const g = grupos.find((x) => x.titulo === c.grupo);
    if (g) g.contas.push(c);
    else grupos.push({ titulo: c.grupo, contas: [c] });
  }

  const aplicarAns = (carteira: "medico_hospitalar" | "odontologica") => {
    const novo: MapaContas = { ...mapa };
    for (const [chave, codigo] of Object.entries(cat.ans_codigos[carteira] ?? {})) {
      novo[chave] = { reduzido: novo[chave]?.reduzido ?? "", codigo, nome: novo[chave]?.nome ?? "" };
    }
    substituir(novo);
  };

  return (
    <div className="mt-6 space-y-5">
      <div className="rounded-2xl bg-white hairline-strong p-6 lg:p-7">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div className="max-w-2xl">
            <div className="text-[11px] uppercase tracking-[0.10em] text-brand-500 font-semibold">Mapeamento da empresa</div>
            <h2 className="font-display text-[20px] font-bold text-ink-900 mt-0.5 leading-tight">Plano de contas de {empresa.nome}</h2>
            <p className="text-[12.5px] text-ink-500 mt-1.5 leading-snug">
              Os lançamentos do módulo usam contas padrão. Informe, para cada uma, o <b>código reduzido</b> que ela tem no plano de contas
              desta empresa na Domínio: é ele que vai no arquivo de importação. A classificação e o nome no plano são opcionais e servem
              para conferência. O plano fica salvo no sistema, separado por empresa.
            </p>
          </div>
          <div className="text-right">
            <div className="font-display text-[28px] font-bold text-ink-900 tab-num leading-none">{comReduzido}<span className="text-ink-400 text-[18px]"> / {cat.contas.length}</span></div>
            <div className="text-[11px] uppercase tracking-[0.08em] text-ink-500 font-semibold mt-1">contas com código reduzido</div>
          </div>
        </div>
        <div className="mt-5 flex flex-wrap gap-2">
          <Botao onClick={() => aplicarAns("medico_hospitalar")}>Aplicar classificação da ANS (médico-hospitalar)</Botao>
          <Botao onClick={() => aplicarAns("odontologica")}>Aplicar classificação da ANS (odontológica)</Botao>
          <Botao onClick={() => baixarArquivo(`plano-de-contas-${slug(empresa.nome) || "empresa"}.csv`, csvPlano(cat, mapa))}>Baixar CSV</Botao>
          <Botao
            variante="fantasma" disabled={Object.keys(mapa).length === 0}
            onClick={() => { if (window.confirm(`Apagar todo o plano de contas de ${empresa.nome}? Esta ação não pode ser desfeita.`)) limpar(); }}
          >
            Limpar o plano desta empresa
          </Botao>
        </div>
        <div className="mt-3 text-[12px] min-h-[18px]" aria-live="polite">
          {gravacao === "salvando" && <span className="text-ink-500">Salvando…</span>}
          {gravacao === "salvo" && <span className="text-emerald-700">Salvo no sistema.</span>}
          {gravacao === "erro" && (
            <span className="text-red-700">
              Não foi possível salvar: {erroGravacao}{" "}
              <button type="button" onClick={salvarAgora} className="underline font-semibold">Tentar de novo</button>
            </span>
          )}
        </div>
        <p className="text-[11.5px] text-ink-400 mt-1 leading-snug">
          As classificações da ANS preenchem só as contas que o plano da agência já tem de forma parecida (contas redutoras da receita por
          tributo federal, estadual e municipal, e a conta de receita por recebimentos em atraso) e vão na coluna Classificação. O código reduzido é sempre
          o da Domínio desta empresa e não vem pronto. As demais contas não existem no plano da ANS e ficam por sua conta.
        </p>
      </div>

      {grupos.map((g) => (
        <Cartao key={g.titulo} titulo={g.titulo}>
          <div className="overflow-x-auto -mx-1">
            <table className="w-full text-[13px] min-w-[800px]">
              <thead>
                <tr className="text-[10.5px] uppercase tracking-[0.08em] text-ink-400">
                  <th className="text-left font-semibold px-1 pb-2">Conta padrão</th>
                  <th className="text-left font-semibold px-1 pb-2 w-[140px]">Código reduzido</th>
                  <th className="text-left font-semibold px-1 pb-2 w-[190px]">Classificação (opcional)</th>
                  <th className="text-left font-semibold px-1 pb-2 w-[220px]">Nome no plano (opcional)</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-ink-100/70">
                {g.contas.map((c) => (
                  <tr key={c.chave} className="align-top">
                    <td className="px-1 py-2.5 pr-4">
                      <div className="font-medium text-ink-900">
                        {c.nome}
                        <TipoContaChip tipo={c.tipo} />
                        <span className="ml-2 text-[10px] uppercase tracking-[0.06em] font-semibold text-ink-400">{c.natureza}</span>
                        {c.perfil === "ans" && (
                          <span className="ml-2 text-[10px] uppercase tracking-[0.06em] font-semibold text-brand-700 bg-brand-50 rounded-full px-1.5 py-0.5">Operadoras</span>
                        )}
                      </div>
                      <div className="text-[11.5px] text-ink-500 leading-snug mt-0.5">{c.uso}</div>
                      {c.fonte && <div className="text-[10.5px] text-ink-400 mt-0.5">{c.fonte}</div>}
                    </td>
                    <td className="px-1 py-2.5">
                      <input
                        value={mapa[c.chave]?.reduzido ?? ""} inputMode="numeric" maxLength={10}
                        onChange={(e) => definir(c.chave, "reduzido", somenteDigitos(e.target.value).slice(0, 10))}
                        placeholder="ex.: 73" aria-label={`Código reduzido de ${c.nome}`} className={`${CAMPO} font-mono`}
                      />
                    </td>
                    <td className="px-1 py-2.5">
                      <input
                        value={mapa[c.chave]?.codigo ?? ""} onChange={(e) => definir(c.chave, "codigo", e.target.value)}
                        placeholder="ex.: 1.2.6.1.1.9.0.9.1" maxLength={60} aria-label={`Classificação de ${c.nome}`} className={`${CAMPO} font-mono`}
                      />
                    </td>
                    <td className="px-1 py-2.5">
                      <input
                        value={mapa[c.chave]?.nome ?? ""} onChange={(e) => definir(c.chave, "nome", e.target.value)}
                        placeholder={c.nome} maxLength={200} aria-label={`Nome de ${c.nome} no seu plano`} className={CAMPO}
                      />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Cartao>
      ))}

      <Cartao
        eyebrow="Referência" titulo="Contas parecidas no plano de contas padrão da ANS"
        direita={<Botao onClick={() => setVerAns((v) => !v)}>{verAns ? "Ocultar" : "Mostrar"}</Botao>}
      >
        {!verAns ? (
          <p className="text-[12.5px] text-ink-500 leading-snug">
            O plano da ANS ainda não tem contas de IBS e CBS: as contas redutoras da receita de tributos diretos (3.2.1.1.1.9 e 3.2.1.1.2.9) e as
            contas do ativo de créditos tributários (1.2.6.1.1) são os pontos mais próximos. Abra a lista para ver os códigos.
          </p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-[12.5px] min-w-[560px]">
              <tbody className="divide-y divide-ink-100/70">
                {cat.plano_ans_referencia.map((c) => (
                  <tr key={c.codigo} className="align-top">
                    <td className="py-2 pr-4 font-mono text-[12px] text-ink-700 whitespace-nowrap">{c.codigo}</td>
                    <td className={`py-2 pr-4 ${c.nivel === "grupo" ? "font-semibold text-ink-800" : "text-ink-700"}`}>
                      {c.nome}
                      <TipoContaChip tipo={c.tipo} />
                    </td>
                    <td className="py-2 text-ink-500">{c.uso}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Cartao>

      <Avisos itens={[cat.aviso_modelo]} titulo="Importante" />
    </div>
  );
}
