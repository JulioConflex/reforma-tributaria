import re
import unicodedata
from fastapi import APIRouter, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel, Field
from typing import Optional
from ..models.schemas import SimulacaoInput
from ..engine.estudo_base import _ptbr
from ..engine.estudo_dados import montar_dados
from ..engine.gerador_estudo import gerar_html_estudo
from .recomendacao import _CREDITO_POR_REGIME

router = APIRouter(prefix="/api/py", tags=["estudo"])


class GerarEstudoRequest(BaseModel):
    empresa_nome: str
    contador_nome: Optional[str] = None
    contador_crc: Optional[str] = None
    input_data: SimulacaoInput
    credito_manual: Optional[bool] = Field(
        default=None,
        description=(
            "True: usa input_data.percentual_credito_entrada em Lucro Presumido e Lucro Real, como o modo "
            "personalizado da tela 'Regime ideal'. False: usa os créditos padrão por regime. "
            "Ausente (clientes antigos): considera personalizado quando o percentual enviado é maior que zero."
        ),
    )


@router.post("/gerar-estudo")
def gerar_estudo(req: GerarEstudoRequest):
    # O estudo usa os mesmos números da tela "Regime ideal" (mesmo crédito por regime e mesmo IRPJ/CSLL),
    # para que a recomendação impressa seja a que o usuário viu. Ver engine/estudo_dados.py.
    try:
        dados = montar_dados(req.input_data, req.credito_manual, _CREDITO_POR_REGIME)
    except ValueError as e:
        # as mensagens do motor trazem valores como "R$ 12,000,000"; aqui vão para a tela do usuário
        raise HTTPException(status_code=400, detail=_ptbr(str(e)))

    html = gerar_html_estudo(req.empresa_nome, dados,
                             contador_nome=req.contador_nome,
                             contador_crc=req.contador_crc)

    safe = re.sub(r"[^\w\-]", "", unicodedata.normalize("NFKD", req.empresa_nome.replace(" ", "_")).encode("ascii", "ignore").decode("ascii"))[:40] or "empresa"
    return Response(
        content=html.encode("utf-8"),
        media_type="text/html; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="estudo-{safe}.html"'},
    )
