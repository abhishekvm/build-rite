export const meta = {
  name: 'retro-readers',
  description: 'Read a month of prompt history in slices; return repeated corrections, waste and stalled work with dated evidence',
  phases: [{ title: 'Read', detail: 'one reader per slice of the prompts file' }],
}

// args — run from /br-retro step 2:
//   prompts: absolute path to prompts-<date>.txt (one line per prompt: "MM-DD HH:MM [project] text")
//   lines: number (line count of that file)
//   rules: [absolute paths] — current rules/memory files, so readers skip corrections already written down
const A = args
const SLICE = 1200 // lines per reader; a month is usually 1–3 slices
const slices = []
for (let start = 1; start <= A.lines; start += SLICE) slices.push({ start, end: Math.min(A.lines, start + SLICE - 1) })
if (slices.length > 4) log(`${slices.length} slices: readers queue 6 at a time`)

const SCHEMA = {
  type: 'object',
  properties: {
    corrections: { type: 'array', items: { type: 'object', properties: {
      rule: { type: 'string', description: 'the rule the user wants followed, as one imperative sentence' },
      times: { type: 'number' },
      dates: { type: 'array', items: { type: 'string' } },
      scope: { type: 'string', enum: ['harness', 'personal'], description: 'harness = any user of a Claude Code harness would want it; personal = names, orgs, envs, tools of this user' },
      already_written: { type: 'boolean', description: 'true if one of the rules files already says this' },
    }, required: ['rule', 'times', 'dates', 'scope', 'already_written'] } },
    waste: { type: 'array', items: { type: 'object', properties: {
      pattern: { type: 'string' }, prompts: { type: 'number', description: 'rough prompt count spent' }, dates: { type: 'array', items: { type: 'string' } },
    }, required: ['pattern', 'prompts', 'dates'] } },
    stalled: { type: 'array', items: { type: 'string' }, description: 'work started in this slice with no sign of finishing; name + last date' },
  },
  required: ['corrections', 'waste', 'stalled'],
}

const results = await parallel(slices.map((s, i) => () => agent(
`Read lines ${s.start}-${s.end} of ${A.prompts} (Read with offset/limit; read every line in your range). Each line is one prompt the user typed to Claude.
Rules already written down (read them first): ${(A.rules || []).join(', ') || 'none'}.
Return:
1. corrections: things the user had to tell Claude more than once (count each time, with dates). One rule per behaviour.
2. waste: behaviours that cost the user time (re-asking, babysitting agents, approving trivial steps, tooling churn, context switching), with a rough prompt count.
3. stalled: work started and not finished in this range.
Every item needs dated evidence from the file; drop anything you cannot date. Never copy secrets, keys or personal data into the output. Read-only: no edits, no network.`,
  { label: `read:${s.start}-${s.end}`, phase: 'Read', schema: SCHEMA, model: 'sonnet', effort: 'low' }
)))
const ok = results.filter(Boolean)
if (ok.length < slices.length) log(`${slices.length - ok.length} slice(s) returned nothing: their lines are not covered`)
return ok
