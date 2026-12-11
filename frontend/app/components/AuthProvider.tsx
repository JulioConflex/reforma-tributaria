"use client";

import { createContext, useCallback, useContext, useEffect, useRef, useState } from "react";
import type { User } from "@supabase/supabase-js";
import { createClient } from "@/lib/supabase/client";
import { carregarPerfil, type Papel } from "@/lib/perfil";

export type { Papel } from "@/lib/perfil";

/**
 * Esperas (ms) entre novas tentativas quando o perfil não pôde ser lido. Somam-se às tentativas
 * internas da biblioteca do Supabase (3, com 1 s, 2 s e 4 s). Depois da última, só uma leitura
 * manual (botão do aviso) ou um novo evento de sessão tenta de novo.
 */
const ESPERAS_RETENTATIVA_MS = [3000, 6000, 12000, 20000, 30000, 60000];

interface AuthCtx {
  user: User | null;
  papel: Papel | null;
  modulos: string[];
  /** true até a primeira leitura do perfil terminar (com sucesso ou não). */
  carregando: boolean;
  /** true quando o perfil de acesso não pôde ser lido (rede ou servidor) e ainda não há dados dele. */
  erroPerfil: boolean;
  /** Tenta ler o perfil de novo agora. */
  recarregarPerfil: () => void;
  sair: () => Promise<void>;
}

const Ctx = createContext<AuthCtx>({
  user: null,
  papel: null,
  modulos: [],
  carregando: true,
  erroPerfil: false,
  recarregarPerfil: () => {},
  sair: async () => {},
});

export function useAuth() {
  return useContext(Ctx);
}

export default function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [papel, setPapel] = useState<Papel | null>(null);
  const [modulos, setModulos] = useState<string[]>([]);
  const [carregando, setCarregando] = useState(true);
  const [erroPerfil, setErroPerfil] = useState(false);
  const recarregarRef = useRef<() => void>(() => {});
  const recarregarPerfil = useCallback(() => recarregarRef.current(), []);

  useEffect(() => {
    const supabase = createClient();
    let ativo = true;
    let vez = 0; // cada leitura nova invalida as anteriores
    let emAndamento: string | null = null; // usuário cuja leitura está em curso
    let perfilDe: string | null = null; // usuário cujo perfil já foi lido com sucesso
    let usuarioAtual: User | null = null;
    let tentativa = 0;
    let timer: ReturnType<typeof setTimeout> | null = null;

    function cancelarTimer() {
      if (timer) {
        clearTimeout(timer);
        timer = null;
      }
    }

    async function carregar(u: User | null, forcar = false) {
      if (!ativo) return;
      usuarioAtual = u;

      if (!u) {
        vez++;
        emAndamento = null;
        perfilDe = null;
        tentativa = 0;
        cancelarTimer();
        setUser(null);
        setPapel(null);
        setModulos([]);
        setErroPerfil(false);
        setCarregando(false);
        return;
      }

      setUser(u);
      if (emAndamento === u.id && !forcar) return; // já existe uma leitura em curso para este usuário
      cancelarTimer();
      const minhaVez = ++vez;
      emAndamento = u.id;

      const r = await carregarPerfil(supabase, u.id);
      if (!ativo || minhaVez !== vez) return;
      emAndamento = null;

      if (r.ok) {
        perfilDe = u.id;
        tentativa = 0;
        setPapel(r.papel);
        setModulos(r.modulos);
        setErroPerfil(false);
      } else {
        console.warn("[auth] não foi possível ler o perfil de acesso:", r.motivo);
        if (perfilDe !== u.id) {
          // Ainda não há perfil lido para este usuário: nada de assumir "basico" nem "master" no escuro.
          // Mantém tudo bloqueado, avisa na tela e tenta de novo sozinho.
          setPapel(null);
          setModulos([]);
          setErroPerfil(true);
          if (tentativa < ESPERAS_RETENTATIVA_MS.length) {
            timer = setTimeout(() => carregar(usuarioAtual), ESPERAS_RETENTATIVA_MS[tentativa++]);
          }
        }
        // Se o perfil deste usuário já tinha sido lido antes, mantém o que está na tela
        // (o próximo evento de sessão atualiza): um erro passageiro não deve rebaixar ninguém.
      }
      setCarregando(false);
    }

    const { data: sub } = supabase.auth.onAuthStateChange((_evento, session) => {
      carregar(session?.user ?? null);
    });

    recarregarRef.current = () => {
      tentativa = 0;
      carregar(usuarioAtual, true);
    };

    return () => {
      ativo = false;
      cancelarTimer();
      sub.subscription.unsubscribe();
    };
  }, []);

  const sair = async () => {
    const supabase = createClient();
    await supabase.auth.signOut();
    window.location.href = "/login";
  };

  return (
    <Ctx.Provider value={{ user, papel, modulos, carregando, erroPerfil, recarregarPerfil, sair }}>
      {erroPerfil && (
        <div
          role="status"
          aria-live="polite"
          className="fixed bottom-4 left-1/2 z-[60] w-[min(92vw,540px)] -translate-x-1/2 rounded-xl border border-amber-300 bg-amber-50 px-4 py-3 text-[13px] leading-snug text-amber-900 shadow-lg"
        >
          <p className="font-semibold">Não foi possível carregar o seu perfil de acesso.</p>
          <p className="mt-0.5">
            O servidor está instável no momento, então alguns módulos podem aparecer bloqueados.
            Se continuar assim, use o botão abaixo ou recarregue a página.
          </p>
          <button
            type="button"
            onClick={recarregarPerfil}
            className="mt-1.5 font-semibold underline underline-offset-2 hover:text-amber-950"
          >
            Tentar agora
          </button>
        </div>
      )}
      {children}
    </Ctx.Provider>
  );
}
