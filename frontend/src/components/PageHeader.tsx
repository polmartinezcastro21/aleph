import type { ReactNode } from 'react'
import { HELP, type HelpTopic } from '../help'
import { Guide } from './Help'
import {
  AlertsArt,
  CompaniesArt,
  ExpensesArt,
  FundsArt,
  GoalsArt,
  LabArt,
  MacroArt,
  PortfoliosArt,
  RankingsArt,
  TaxArt,
  WealthArt,
} from './Illustrations'

// El dibujo de cada sección del menú.
const ART: Record<string, ReactNode> = {
  portfolios: <PortfoliosArt />,
  wealth: <WealthArt />,
  planning: <GoalsArt />,
  expenses: <ExpensesArt />,
  tax: <TaxArt />,
  calendar: <GoalsArt />,
  explore: <RankingsArt />,
  analysis: <CompaniesArt />,
  funds: <FundsArt />,
  macro: <MacroArt />,
  tests: <LabArt />,
  alerts: <AlertsArt />,
}

/** Primera frase de la explicación: la cabecera dice para qué sirve, sin el párrafo entero. */
const firstSentence = (text: string) => text.split(/(?<=[.:])\s/)[0]

/** Cabecera de cada sección: título, para qué sirve, su dibujo y «Cómo leer esta sección». */
export function PageHeader({ section, title, topic }: { section: string; title: string; topic: HelpTopic }) {
  const help = HELP[topic]
  return (
    <header className="page-header">
      <div className="page-header-text">
        <h1>{title}</h1>
        {help && <p className="muted">{firstSentence(help.what)}</p>}
        {help && <Guide topic={topic} />}
      </div>
      {ART[section] && <div className="page-header-art">{ART[section]}</div>}
    </header>
  )
}
