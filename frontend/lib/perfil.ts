import type { SupabaseClient } from "@supabase/supabase-js";

export type Papel = "basico" | "completo" | "contador" | "master";

/** Módulos liberados para o perfil master (ele não depende da tabela de permissões). */
export const TODOS_MODULOS = [
  "tributos",
  "markup",
  "comparador",
  "split_payment",
  "simples_nacional",
  "contador",
  "ferramentas",
];

export type ResultadoPerfil =
  | { ok: true; papel: Papel; modulos: string[] }
  | { ok: false; motivo: string };

/**
 * Lê o papel do usuário e os módulos liberados para ele.
 *
 * Diferencia duas situações que antes eram tratadas como a mesma coisa:
 *  - o servidor respondeu e não existe perfil para o usuário: vale "basico" (comportamento antigo);
 *  - a consulta FALHOU (rede, erro 5xx do Cloudflare, token inválido...): devolve `ok: false`.
 *
 * Quem chama decide o que fazer com a falha (manter o que já estava na tela e tentar de novo).
 * Assim um erro passageiro do servidor não rebaixa um usuário master para "basico" em silêncio.
 */
export async function carregarPerfil(
  supabase: Pick<SupabaseClient, "from">,
  userId: string,
): Promise<ResultadoPerfil> {
  const { data: perfil, error: erroPerfil } = await supabase
    .from("profiles")
    .select("papel")
    .eq("id", userId)
    .maybeSingle();
  if (erroPerfil) return { ok: false, motivo: erroPerfil.message };

  const papel = (perfil?.papel as Papel | undefined) ?? "basico";
  if (papel === "master") return { ok: true, papel, modulos: TODOS_MODULOS };

  const { data: perms, error: erroPerms } = await supabase
    .from("profile_permissions")
    .select("modulo, permitido")
    .eq("papel", papel);
  if (erroPerms) return { ok: false, motivo: erroPerms.message };

  const modulos = (perms ?? [])
    .filter((r: { modulo: string; permitido: boolean }) => r.permitido)
    .map((r: { modulo: string; permitido: boolean }) => r.modulo);
  return { ok: true, papel, modulos };
}
