"use client";

import { useState } from "react";
import { usePlano } from "./cadastro";
import { Botao, baixarArquivo, copiarTexto, csvLancamentos, tsvLancamentos } from "./comum";
import ExportarDominio from "./ExportarDominio";
import type { GrupoLancamento } from "./tipos";

/*
 * Botões de exportação dos lançamentos: copiar para o Excel (tabulado), baixar CSV e gerar o
 * arquivo de importação da Domínio. dataSugerida é a data que já vem preenchida no arquivo da Domínio.
 */
export default function BarraExportar({
  grupos, nomeArquivo, dataSugerida,
}: { grupos: GrupoLancamento[]; nomeArquivo: string; dataSugerida?: string }) {
  const { mapa } = usePlano();
  const [copiado, setCopiado] = useState(false);
  const [dominio, setDominio] = useState(false);

  const copiar = async () => {
    if (await copiarTexto(tsvLancamentos(grupos, mapa))) {
      setCopiado(true);
      setTimeout(() => setCopiado(false), 1800);
    }
  };

  return (
    <>
      <Botao onClick={copiar}>{copiado ? "Copiado" : "Copiar para o Excel"}</Botao>
      <Botao onClick={() => baixarArquivo(`${nomeArquivo}.csv`, csvLancamentos(grupos, mapa))}>Baixar CSV</Botao>
      <Botao onClick={() => setDominio(true)} disabled={grupos.length === 0}>Exportar para a Domínio</Botao>
      {dominio && (
        <ExportarDominio grupos={grupos} nomeArquivo={nomeArquivo} dataSugerida={dataSugerida} onFechar={() => setDominio(false)} />
      )}
    </>
  );
}
