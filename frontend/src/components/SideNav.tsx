import { useEffect, useRef, type KeyboardEvent } from 'react'
import { Link, useNavigate } from 'react-router'

import { ABAS, idDaAba } from './abas'

/** Índice de destino de uma tecla no padrão de abas do WAI-ARIA, ou null se a tecla não é nossa. */
function destino(evento: KeyboardEvent, atual: number): number | null {
  if (evento.altKey || evento.ctrlKey || evento.metaKey) return null
  const total = ABAS.length
  const mapa: Partial<Record<string, number>> = {
    ArrowDown: (atual + 1) % total,
    ArrowRight: (atual + 1) % total,
    ArrowUp: (atual - 1 + total) % total,
    ArrowLeft: (atual - 1 + total) % total,
    Home: 0,
    End: total - 1,
  }
  return mapa[evento.key] ?? null
}

export function SideNav({ selecionada, painel }: { selecionada: number; painel: string }) {
  const itens = useRef<(HTMLAnchorElement | null)[]>([])
  const lista = useRef<HTMLDivElement>(null)
  const navegar = useNavigate()

  // Voltar e Avançar do navegador trocam a aba sem mover o foco: leva o foco junto.
  useEffect(() => {
    if (lista.current?.contains(document.activeElement)) itens.current[selecionada]?.focus()
  }, [selecionada])

  function aoTeclar(evento: KeyboardEvent, atual: number) {
    const indice = destino(evento, atual)
    const aba = indice === null ? undefined : ABAS[indice]
    if (indice === null || !aba) return
    evento.preventDefault()
    itens.current[indice]?.focus()
    void navegar(aba.rota)
  }

  return (
    <nav className="side-nav">
      <div ref={lista} role="tablist" aria-orientation="vertical" aria-label="Abas">
        {ABAS.map(({ rotulo, rota }, indice) => (
          <Link
            key={rota}
            ref={(elemento) => {
              itens.current[indice] = elemento
            }}
            id={idDaAba(rota)}
            to={rota}
            role="tab"
            className="side-nav-item"
            aria-selected={indice === selecionada}
            aria-controls={painel}
            tabIndex={indice === selecionada ? 0 : -1}
            onKeyDown={(evento) => {
              aoTeclar(evento, indice)
            }}
          >
            {rotulo}
          </Link>
        ))}
      </div>
    </nav>
  )
}
