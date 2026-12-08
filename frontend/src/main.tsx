import { useEffect, useRef, useState, type FormEvent } from 'react'
import { createRoot } from 'react-dom/client'
import {
  ArrowDown, ArrowLeft, ArrowRight, ArrowUpRight, BookOpen, Braces, Check,
  ChevronDown, CircleAlert, FileCode2, Github, GitBranch, ListChecks, LoaderCircle,
  ScanLine, ShieldCheck, Star, TriangleAlert,
} from 'lucide-react'
import './styles.css'

type Severity = 'high' | 'medium' | 'low'
type Finding = {
  rule_id: string; category: string; severity: Severity; title: string;
  path: string; line: number | null; evidence: string; explanation: string; remediation: string;
}
type Recommendation = {
  rule_id: string; title: string; what: string; origin: 'ai' | 'fallback'; why: string;
  how: string; learn: string; verify: string; reference: { title: string; url: string };
}
type Report = {
  id: string; example: boolean;
  repository: { name: string; branch: string; commit: string; stars: number };
  coverage: { recognized_paths: number; eligible_files: number; scanned_files: number; skipped_files: number;
    python_files: number; parsed_python_files: number; tree_complete: boolean; languages: string[];
    repository_evidence: Record<string, { count: number; paths: string[] }> };
  score: { overall: number | null; version: number; categories: Record<string, { score: number | null; weight: number }> };
  finding_count: number; findings: Finding[]; roadmap: Recommendation[];
}
type AuditState = { kind: 'idle' } | { kind: 'loading' } |
  { kind: 'error'; message: string } | { kind: 'report'; report: Report }
type Filter = 'all' | Severity

const names: Record<string, string> = {
  security: 'Security', quality: 'Code quality', testing: 'Testing', deployment: 'Deployment',
  documentation: 'Documentation', dependencies: 'Dependencies', reliability: 'Error handling',
}
const categories = Object.keys(names)
const severities: Severity[] = ['high', 'medium', 'low']
const evidenceLabels: Record<string, string> = {
  documentation: 'README', testing: 'Tests', dependencies: 'Build and dependency files',
  deployment: 'Deployment files', ci: 'CI configurations', environment: 'Environment files',
}

async function getReport(url: string, options?: RequestInit): Promise<Report> {
  const response = await fetch(url, options)
  const data = await response.json()
  if (!response.ok) throw new Error(data.message ?? 'SafeShip could not load this report.')
  return data
}

function ScoreRing({ score }: { score: number | null }) {
  return (
    <div className="score-ring" aria-label={score === null ? 'No readiness score' : 'Readiness score ' + score + ' out of 100'}>
      <svg viewBox="0 0 120 120" aria-hidden="true">
        <circle className="track" cx="60" cy="60" r="51" />
        {score !== null && <circle className="progress" cx="60" cy="60" r="51" pathLength="100"
          strokeDasharray={score + ' 100'} transform="rotate(-90 60 60)" />}
      </svg>
      <div><strong>{score ?? '–'}</strong><span>{score === null ? 'Unscored' : '/ 100'}</span></div>
    </div>
  )
}

function App() {
  const [url, setUrl] = useState('')
  const [state, setState] = useState<AuditState>({ kind: 'idle' })
  const [example, setExample] = useState<Report>()
  const resultRef = useRef<HTMLElement>(null)
  const inputRef = useRef<HTMLInputElement>(null)
  const requestRef = useRef<AbortController | null>(null)

  useEffect(() => {
    const controller = new AbortController()
    getReport('/api/demo/flawed', { signal: controller.signal }).then(setExample).catch(() => {})
    return () => controller.abort()
  }, [])

  useEffect(() => {
    if (state.kind === 'report') resultRef.current?.focus()
  }, [state])

  async function run(input: { example: string } | { url: string }) {
    requestRef.current?.abort()
    const controller = new AbortController()
    requestRef.current = controller
    setState({ kind: 'loading' })
    try {
      const report = 'example' in input
        ? await getReport('/api/demo/' + input.example, { signal: controller.signal })
        : await getReport('/api/audits', {
            method: 'POST', headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(input), signal: controller.signal,
          })
      if (!controller.signal.aborted) setState({ kind: 'report', report })
    } catch (error) {
      if (!controller.signal.aborted) {
        setState({ kind: 'error', message: error instanceof Error ? error.message : 'The audit failed.' })
      }
    }
  }

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    void run({ url })
  }

  function reset() {
    setState({ kind: 'idle' })
    window.scrollTo({ top: 0, behavior: 'auto' })
    window.requestAnimationFrame(() => inputRef.current?.focus())
  }

  return (
    <>
      <a className="skip" href="#main">Skip to content</a>
      <header className="site-header">
        <div className="shell header-inner">
          <a className="brand" href="/"><span className="brand-icon"><ShieldCheck size={20} /></span>SafeShip</a>
          <a className="github-link" href="https://github.com/AnuragDube/SafeShip" target="_blank" rel="noreferrer">
            <Github size={17} /> <span>GitHub</span><ArrowUpRight size={13} />
          </a>
        </div>
      </header>
      <main id="main" className="shell">
        {state.kind === 'report' ? (
          <ReportView key={state.report.id} report={state.report} target={resultRef}
            onReset={reset} onExample={() => void run({
              example: state.report.repository.name.endsWith('improved') ? 'flawed' : 'improved',
            })} />
        ) : (
          <>
            <section className="hero" aria-labelledby="hero-title">
              <div className="hero-copy">
                <p className="eyebrow"><ScanLine size={16} /> Production readiness auditor</p>
                <h1 id="hero-title">From localhost<br />to <em>production.</em></h1>
                <p className="lede">Audit a public GitHub repository. See the evidence behind each finding and get a prioritized roadmap for what to fix.</p>
                <form onSubmit={submit} className="audit-form">
                  <label htmlFor="repository">GitHub repository URL</label>
                  <div className="input-row">
                    <div className="field"><Github size={19} /><input ref={inputRef} id="repository"
                      type="url" maxLength={200} value={url} onChange={event => setUrl(event.target.value)}
                      placeholder="https://github.com/owner/repo" required autoComplete="url" /></div>
                    <button className="primary" disabled={state.kind === 'loading'} type="submit">
                      {state.kind === 'loading' ? <><LoaderCircle size={17} className="spin" /> Auditing</> : <>Run audit <ArrowRight size={17} /></>}
                    </button>
                  </div>
                </form>
                {state.kind === 'loading' && (
                  <div className="feedback" role="status"><LoaderCircle size={17} className="spin" />
                    Reading the snapshot, checking files, and preparing your roadmap. This may take up to 35 seconds.</div>
                )}
                {state.kind === 'error' && (
                  <div className="feedback error" role="alert"><CircleAlert size={17} />{state.message}</div>
                )}
                <div className="hero-meta"><ShieldCheck size={16} /> Read-only analysis <span aria-hidden="true">·</span> Public GitHub repositories</div>
              </div>
              <aside className="preview" aria-labelledby="preview-title">
                <div className="preview-top"><div><p className="preview-label"><FileCode2 size={15} /> Sample audit</p>
                  <h2 id="preview-title">Python status app</h2></div><span className="sample-symbol"><Braces size={20} /></span></div>
                <div className="preview-score">
                  {example ? <ScoreRing score={example.score.overall} /> : <div className="ring-placeholder" />}
                  <div><h3>Readiness score</h3><p>{example ? example.findings.length + ' findings across ' +
                    new Set(example.findings.map(finding => finding.category)).size + ' categories' : 'An example report from the evaluation suite'}</p></div>
                </div>
                <div className="preview-metrics">
                  {['security', 'testing', 'deployment'].map(category => (
                    <div key={category}><span>{names[category]}</span>
                      <progress max={100} value={example?.score.categories[category].score ?? 0}
                        aria-label={names[category]} /><strong>{example?.score.categories[category].score ?? '–'}</strong>
                    </div>
                  ))}
                </div>
                <button className="preview-button" type="button" onClick={() => void run({ example: 'flawed' })}
                  disabled={state.kind === 'loading'}>Explore sample report <ArrowUpRight size={17} /></button>
              </aside>
            </section>
            <section className="how" aria-labelledby="how-title">
              <div className="how-heading"><h2 id="how-title">What’s in an audit</h2><ArrowDown size={19} aria-hidden="true" /></div>
              <div className="features">
                <article><span><ScanLine size={21} /></span><h3>Scan coverage</h3><p>See which files were inspected and what fell outside the scan.</p></article>
                <article><span><ListChecks size={21} /></span><h3>Evidence and scoring</h3><p>Trace deductions to observable findings, with file and line locations.</p></article>
                <article><span><BookOpen size={21} /></span><h3>Learning roadmap</h3><p>Work through prioritized improvements, verification steps, and engineering references.</p></article>
              </div>
            </section>
          </>
        )}
      </main>
      <footer className="shell site-footer"><span>SafeShip</span><span>Readiness scores are educational estimates.</span></footer>
    </>
  )
}

function ReportView({ report, target, onReset, onExample }: {
  report: Report; target: { current: HTMLElement | null }; onReset: () => void; onExample: () => void;
}) {
  const [filter, setFilter] = useState<Filter>('all')
  const [section, setSection] = useState<'findings' | 'roadmap'>('findings')
  const visible = filter === 'all' ? report.findings : report.findings.filter(item => item.severity === filter)
  const coverage = report.coverage
  const assessedCount = categories.filter(category => report.score.categories[category].score !== null).length
  const improved = report.repository.name.endsWith('improved')
  return (
    <section className="report" ref={target} tabIndex={-1} aria-labelledby="report-title">
      <div className="report-nav">
        <button className="text-button" onClick={onReset}><ArrowLeft size={16} /> New audit</button>
        {report.example && <button className="text-button" onClick={onExample}>
          View {improved ? 'flawed' : 'improved'} sample <ArrowRight size={16} /></button>}
      </div>
      <div className="report-heading">
        <p className="eyebrow"><ShieldCheck size={16} /> {report.example ? 'Sample audit' : 'Repository audit'}</p>
        <h1 id="report-title">{report.repository.name}</h1>
        <div className="repo-meta">
          <span><GitBranch size={15} /> {report.repository.branch}</span>
          {report.repository.commit && <code title={report.repository.commit}>{report.repository.commit.slice(0, 10)}</code>}
          {!report.example && <span><Star size={15} /> {report.repository.stars.toLocaleString()}</span>}
          {coverage.languages.length > 0 && <span><Braces size={15} /> {coverage.languages.join(', ')}</span>}
        </div>
      </div>
      <div className="overview">
        <div className="report-score"><ScoreRing score={report.score.overall} />
          <div><h2>Readiness score</h2><p>{assessedCount} of {categories.length} categories assessed.</p></div></div>
        <div className="breakdown"><h2>Category breakdown</h2><div className="category-grid">
          {categories.map(category => {
            const item = report.score.categories[category]
            return <div className="category" key={category}><div><span>{names[category]}</span><strong>{item.score ?? '–'}</strong></div>
              {item.score === null
                ? <small>Not assessed</small>
                : <><progress value={item.score} max={100} aria-label={names[category]} />
                    <small>Base weight {item.weight}</small></>}</div>
          })}
        </div></div>
      </div>
      <details className="coverage">
        <summary><ScanLine size={18} /> Scan coverage
          <span>{coverage.recognized_paths} recognized paths</span><ChevronDown size={17} /></summary>
        <p>{coverage.tree_complete ? 'GitHub returned a complete index.' : 'GitHub truncated the index. Repository-wide absence checks were skipped.'}
          {' '}Repository-level checks identify file conventions by path. Languages are inferred from file extensions.</p>
        {coverage.eligible_files > 0 &&
          <p>Read {coverage.scanned_files} of {coverage.eligible_files} candidate content files and parsed {coverage.parsed_python_files} of {coverage.python_files} selected Python files. Content checks cover Python source and requirements files.</p>}
        {coverage.eligible_files === 0 && <p>This audit used repository paths. Source analysis is available for Python.</p>}
        <dl className="repository-evidence">
          {Object.entries(evidenceLabels).map(([kind, label]) => {
            const item = coverage.repository_evidence[kind]
            return item.count > 0 && <div key={kind}><dt>{label} ({item.count})</dt>
              {item.paths.map(path => <dd key={path}><code>{path}</code></dd>)}</div>
          })}
        </dl>
        <p>Each audit reads up to 32 content files (96 KiB per file). Runtime behavior, dependency advisories, and deployment health are outside this scan.</p>
        {report.finding_count > report.findings.length &&
          <p>Showing {report.findings.length} of {report.finding_count} findings. The score and roadmap include all observed findings.</p>}
        <p>Each assessed category starts at 100. Each distinct rule and file deducts 36 points for high severity, 20 for medium, and 9 for low. The overall score uses only assessed categories.</p>
      </details>
      <div className="report-tabs" aria-label="Report sections">
        <button onClick={() => setSection('findings')} aria-pressed={section === 'findings'}><ListChecks size={17} /> Findings <span>{report.findings.length}</span></button>
        <button onClick={() => setSection('roadmap')} aria-pressed={section === 'roadmap'}><BookOpen size={17} /> Roadmap <span>{report.roadmap.length}</span></button>
      </div>
      {section === 'findings' ? (
        <section aria-label="Findings">
          <div className="filters" aria-label="Filter by severity">
            {(['all', ...severities] as Filter[]).map(level => (
              <button key={level} onClick={() => setFilter(level)} aria-pressed={level === filter}>
                {level === 'all' ? 'All' : level[0].toUpperCase() + level.slice(1)}
                <span>{level === 'all' ? report.findings.length : report.findings.filter(item => item.severity === level).length}</span>
              </button>
            ))}
          </div>
          {visible.length ? visible.map(item => (
            <details className="finding" key={[item.rule_id, item.path, item.line].join(':')}>
              <summary><span className={'severity ' + item.severity}><TriangleAlert size={13} />{item.severity}</span>
                <span className="finding-title">{item.title}<small>{item.rule_id} · {names[item.category]}</small></span>
                <code>{item.path === '.' ? 'Repository root' : item.path}{item.line !== null ? ':' + item.line : ''}</code>
                <ChevronDown size={17} /></summary>
              <div className="finding-body"><h3>Observed evidence</h3><p>{item.evidence}</p><h3>Why it matters</h3><p>{item.explanation}</p><h3>Recommended fix</h3><p>{item.remediation}</p></div>
            </details>
          )) : <div className="empty"><Check size={21} /> {filter === 'all' ? 'No findings in the inspected scope.' : 'No findings at this severity.'}</div>}
        </section>
      ) : (
        <section className="roadmap" aria-label="Improvement roadmap">
          {report.roadmap.length ? report.roadmap.map((item, index) => (
            <article key={item.rule_id} className="recommendation">
              <div className="recommendation-header"><h3>{index + 1}. {item.title}</h3>
                <span className="origin">{item.origin === 'ai' ? 'AI-selected guidance' : 'Built-in guidance'}</span></div>
              <p>{item.what}</p>
              <dl><div><dt>Why it matters</dt><dd>{item.why}</dd></div><div><dt>How to improve it</dt><dd>{item.how}</dd></div>
                <div><dt>What to learn</dt><dd>{item.learn}</dd></div><div><dt>Verify the change</dt><dd>{item.verify}</dd></div></dl>
              <a href={item.reference.url} target="_blank" rel="noreferrer">{item.reference.title} <ArrowUpRight size={15} /></a>
            </article>
          )) : <div className="empty"><Check size={21} /> There are no recommendations for this scan.</div>}
        </section>
      )}
    </section>
  )
}

createRoot(document.getElementById('root')!).render(<App />)
