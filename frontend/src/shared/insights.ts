import { getCachedCsrfToken } from './api/client'

export type InsightKind = 'practice' | 'event'

export interface InsightTracking {
  kind: InsightKind
  attempt: string
}

interface InteractionState {
  lastEnterAt: number | null
  dwellMs: number
  firstAnswerMs: number | null
  sequence: string[]
  maxScrollPct: number | null
  position: number | null
}

export interface InteractionPayload {
  questionId: string
  dwellMs: number
  firstAnswerMs: number | null
  answerChanges: number
  answerSequence: string | null
  maxScrollPct: number | null
  positionInAttempt: number | null
}

export class InteractionTracker {
  private states = new Map<string, InteractionState>()
  private dirty = new Set<string>()
  private currentId: string | null = null

  constructor(private tracking: InsightTracking) {}

  private state(id: string): InteractionState {
    let s = this.states.get(id)
    if (!s) {
      s = {
        lastEnterAt: null,
        dwellMs: 0,
        firstAnswerMs: null,
        sequence: [],
        maxScrollPct: null,
        position: null,
      }
      this.states.set(id, s)
    }
    return s
  }

  private activeElapsed(s: InteractionState): number {
    return s.dwellMs + (s.lastEnterAt !== null ? Date.now() - s.lastEnterAt : 0)
  }

  private accumulate(id: string) {
    const s = this.states.get(id)
    if (!s || s.lastEnterAt === null) return
    s.dwellMs += Date.now() - s.lastEnterAt
    s.lastEnterAt = null
    this.dirty.add(id)
  }

  enter(questionId: string, position: number | null = null) {
    if (this.currentId === questionId) return
    if (this.currentId) this.accumulate(this.currentId)
    const s = this.state(questionId)
    if (position !== null) s.position = position
    s.lastEnterAt = Date.now()
    this.currentId = questionId
  }

  leave() {
    if (this.currentId) {
      this.accumulate(this.currentId)
      this.currentId = null
    }
  }

  pause() {
    if (this.currentId) this.accumulate(this.currentId)
  }

  resume() {
    if (!this.currentId) return
    const s = this.state(this.currentId)
    if (s.lastEnterAt === null) s.lastEnterAt = Date.now()
  }

  noteAnswer(questionId: string, letter: string) {
    const s = this.state(questionId)
    const normalized = letter.trim().toUpperCase()
    if (!normalized) return
    if (s.sequence[s.sequence.length - 1] === normalized) return
    if (s.sequence.length === 0) {
      // Active time until the first pick — excludes tab-away / paused spans.
      s.firstAnswerMs = Math.round(this.activeElapsed(s))
    }
    s.sequence.push(normalized)
    this.dirty.add(questionId)
  }

  noteScroll(questionId: string, pct: number) {
    const s = this.state(questionId)
    const clamped = Math.max(0, Math.min(100, Math.round(pct)))
    if (s.maxScrollPct === null || clamped > s.maxScrollPct) {
      s.maxScrollPct = clamped
      this.dirty.add(questionId)
    }
  }

  clearScroll(questionId: string) {
    const s = this.state(questionId)
    if (s.maxScrollPct !== null) {
      s.maxScrollPct = null
      this.dirty.add(questionId)
    }
  }

  private payload(questionId: string): InteractionPayload {
    const s = this.states.get(questionId)!
    const sequence = s.sequence.join('>').slice(0, 64)
    return {
      questionId,
      dwellMs: s.dwellMs,
      firstAnswerMs: s.firstAnswerMs,
      answerChanges: Math.max(0, s.sequence.length - 1),
      answerSequence: sequence || null,
      maxScrollPct: s.maxScrollPct,
      positionInAttempt: s.position,
    }
  }

  flush(): boolean {
    this.leave()
    return this.send()
  }

  flushSoft(): boolean {
    if (this.currentId) {
      const id = this.currentId
      this.accumulate(id)
      const s = this.states.get(id)
      if (s) s.lastEnterAt = Date.now()
    }
    return this.send()
  }

  private send(): boolean {
    if (this.dirty.size === 0) return true
    const interactions = [...this.dirty].map((id) => this.payload(id))
    const token = getCachedCsrfToken()
    if (!token) return false
    this.dirty.clear()
    fetch('/api/v1/insights/interactions', {
      method: 'POST',
      credentials: 'same-origin',
      keepalive: true,
      headers: {
        'Content-Type': 'application/json',
        'X-CSRFToken': token,
      },
      body: JSON.stringify({
        kind: this.tracking.kind,
        attempt: this.tracking.attempt,
        interactions,
      }),
    }).catch(() => {})
    return true
  }
}
