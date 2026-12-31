// Check My Understanding. Each answer is answerable from this project's README or code.
export interface Question {
  id: string;
  question: string;
  options: [string, string, string, string];
  correct: number;
  explanation: string;
}

export const QUESTIONS: Question[] = [
  {
    id: 'percentile-method',
    question: 'Which percentile method does the summary use, and why?',
    options: [
      'Nearest rank, because it is the fastest to compute',
      'Linear interpolation between closest ranks, the same as PostgreSQL percentile_cont',
      'The maximum value, because it is the safest for alerts',
      'A moving average over the last 10 runs',
    ],
    correct: 1,
    explanation: 'app/tools.py percentile() interpolates between closest ranks (PERCENTILE.INC). A reviewer can recompute the same numbers in SQL.',
  },
  {
    id: 'success-rate-none',
    question: 'When is success_rate returned as null?',
    options: [
      'When the tenant has no runs at all in the window',
      'When no run has reached a finished status (succeeded, failed or cancelled)',
      'When the window is 7d',
      'When a run has zero latency',
    ],
    correct: 1,
    explanation: 'summary() divides succeeded runs by finished runs. With no finished runs there is no denominator, so the value is None rather than a made-up number.',
  },
  {
    id: 'cancelled-counts',
    question: 'How is a cancelled run counted in the success rate?',
    options: [
      'It is ignored completely',
      'It is a success',
      'It is in the denominator as a finished run but not in the numerator as a success',
      'It counts as running',
    ],
    correct: 2,
    explanation: 'FINISHED_STATUSES includes cancelled, so it is in the denominator. Only succeeded runs count in the numerator.',
  },
  {
    id: 'tenant-source',
    question: 'Where does the tenant id come from for an API call?',
    options: [
      'The JSON request body, field tenant_id',
      'The X-Tenant-Id header set by the gateway',
      'The model output of the operator assistant',
      'The run_id prefix',
    ],
    correct: 1,
    explanation: 'get_tenant() in app/main.py reads the X-Tenant-Id header. The body and model output never choose the tenant, so one tenant cannot read another.',
  },
  {
    id: 'duplicate-event',
    question: 'What happens when the same event (same run and seq) is posted twice with identical content?',
    options: [
      'It returns 409 and stores a second copy',
      'It returns 200 and stores nothing new',
      'It overwrites the first copy with the second',
      'It returns 500',
    ],
    correct: 1,
    explanation: '_insert_once() returns the stored record with created=False for an identical replay, and the route answers 200. Different content for the same key returns 409.',
  },
  {
    id: 'trace-order',
    question: 'What sets the order of the steps in a rebuilt trace?',
    options: [
      'The order in which the events arrived at the server',
      'The stored seq number of each event',
      'Alphabetical order of the event type',
      'The duration of each step, longest first',
    ],
    correct: 1,
    explanation: 'trace() sorts the events by seq. The arrival order is not used, so a rebuilt trace reproduces the stored step order.',
  },
  {
    id: 'attribute-allowlist',
    question: 'Why are trace attributes an allowlist rather than a denylist?',
    options: [
      'An allowlist is faster to compute',
      'A new free-text field is dropped by default, so it cannot leak until someone approves it',
      'A denylist cannot store numbers',
      'The PRD asks for a denylist',
    ],
    correct: 1,
    explanation: 'ATTRIBUTE_ALLOWLIST in app/tools.py names the only keys a trace step may show. A denylist would miss the field nobody thought to block.',
  },
  {
    id: 'cloudwatch-dimension',
    question: 'Which dimension does the CloudWatch sink send with each KPI?',
    options: [
      'Tenant',
      'Agent name',
      'Model name',
      'Window',
    ],
    correct: 3,
    explanation: 'CloudWatchSink.publish() uses one dimension, Window. Tenant, agent and model names would multiply the metrics and could carry personal data.',
  },
  {
    id: 'agent-design',
    question: 'Why is the operator assistant a plain loop and not a LangGraph graph?',
    options: [
      'LangGraph cannot run on Python 3.12',
      'The PRD has no workflow, branch or approval gate that needs a graph',
      'The model is not allowed to choose tools',
      'The assistant writes to the database',
    ],
    correct: 1,
    explanation: 'The README explains that the PRD has no workflow or approval gate. ObservabilityAgent routes one question to one read-only tool, so a graph would add machinery without control.',
  },
];
