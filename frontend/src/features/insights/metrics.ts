export interface MetricDef {
  key: string
  label: string
  help: string
}

export const INSIGHT_METRICS: MetricDef[] = [
  { key: 'attempts', label: 'insights.attempts', help: 'insights.help.attempts' },
  { key: 'accuracy', label: 'insights.accuracy', help: 'insights.help.accuracy' },
  { key: 'avgDwell', label: 'insights.avgDwell', help: 'insights.help.avgDwell' },
  {
    key: 'avgDwellCorrect',
    label: 'insights.avgDwellCorrect',
    help: 'insights.help.avgDwellCorrect',
  },
  { key: 'avgDwellWrong', label: 'insights.avgDwellWrong', help: 'insights.help.avgDwellWrong' },
  {
    key: 'avgFirstAnswer',
    label: 'insights.avgFirstAnswer',
    help: 'insights.help.avgFirstAnswer',
  },
  {
    key: 'avgDeliberation',
    label: 'insights.avgDeliberation',
    help: 'insights.help.avgDeliberation',
  },
  { key: 'dwellP50', label: 'insights.dwellP50', help: 'insights.help.dwellP50' },
  { key: 'dwellP90', label: 'insights.dwellP90', help: 'insights.help.dwellP90' },
  { key: 'rapidGuess', label: 'insights.rapidGuess', help: 'insights.help.rapidGuess' },
  { key: 'flipFlop', label: 'insights.flipFlop', help: 'insights.help.flipFlop' },
  { key: 'dropOff', label: 'insights.dropOff', help: 'insights.help.dropOff' },
  { key: 'avgScroll', label: 'insights.avgScroll', help: 'insights.help.avgScroll' },
  { key: 'wordCount', label: 'insights.wordCount', help: 'insights.help.wordCount' },
  {
    key: 'dwellPer100Words',
    label: 'insights.dwellPer100Words',
    help: 'insights.help.dwellPer100Words',
  },
]

export const INSIGHT_FLAGS: MetricDef[] = [
  {
    key: 'hard_content',
    label: 'insights.flag_hard_content',
    help: 'insights.help.flag_hard_content',
  },
  {
    key: 'poor_readability',
    label: 'insights.flag_poor_readability',
    help: 'insights.help.flag_poor_readability',
  },
  {
    key: 'misconception',
    label: 'insights.flag_misconception',
    help: 'insights.help.flag_misconception',
  },
]