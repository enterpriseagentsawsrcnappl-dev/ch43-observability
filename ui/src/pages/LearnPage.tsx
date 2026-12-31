import { useState } from 'react';
import { QUESTIONS } from '../content/quizzes';
import { Card, PageHeader } from '../components/ui';

/** Check My Understanding: one question at a time, immediate feedback, a score at the end. */
export function LearnPage() {
  const [index, setIndex] = useState(0);
  const [answers, setAnswers] = useState<(number | null)[]>(() => QUESTIONS.map(() => null));
  const done = index >= QUESTIONS.length;
  const q = QUESTIONS[index];
  const chosen = done ? null : answers[index];
  const score = answers.reduce<number>((n, a, i) => (a === QUESTIONS[i].correct ? n + 1 : n), 0);

  const pick = (option: number) => {
    if (chosen !== null) return;
    setAnswers((prev) => prev.map((a, i) => (i === index ? option : a)));
  };

  const restart = () => {
    setAnswers(QUESTIONS.map(() => null));
    setIndex(0);
  };

  return (
    <>
      <PageHeader eyebrow="Learn" title="Check My Understanding" subtitle={`${QUESTIONS.length} questions from this project's code and README. One answer is correct.`} />
      <div className="quiz-progress" role="progressbar" aria-valuemin={0} aria-valuemax={QUESTIONS.length} aria-valuenow={Math.min(index, QUESTIONS.length)} aria-label="Quiz progress">
        <div className="quiz-progress-fill" style={{ width: `${(Math.min(index, QUESTIONS.length) / QUESTIONS.length) * 100}%` }} />
      </div>

      {done ? (
        <Card title="Result" delay={0}>
          <div className="result">
            <span className="score-ring">{score} / {QUESTIONS.length}</span>
            <p>{score === QUESTIONS.length ? 'All correct.' : 'Review the Knowledge Base pages, then try again.'}</p>
            <button type="button" className="btn btn-primary" onClick={restart}>Start again</button>
          </div>
        </Card>
      ) : (
        <Card key={q.id} title={`Question ${index + 1} of ${QUESTIONS.length}`} delay={0}>
          <p className="question">{q.question}</p>
          <ul className="option-list">
            {q.options.map((opt, i) => {
              const isChosen = chosen === i;
              const cls = chosen === null ? '' : i === q.correct ? 'option-correct' : isChosen ? 'option-wrong' : '';
              return (
                <li key={opt}>
                  <button type="button" className={`option ${cls}`} onClick={() => pick(i)} disabled={chosen !== null} aria-pressed={isChosen}>
                    <span className="option-letter">{String.fromCharCode(65 + i)}</span>
                    <span>{opt}</span>
                  </button>
                </li>
              );
            })}
          </ul>
          {chosen !== null && (
            <div className="explain" role="status">
              <strong>{chosen === q.correct ? 'Correct.' : 'Not quite.'}</strong> {q.explanation}
            </div>
          )}
          <div className="card-actions">
            <button type="button" className="btn btn-primary" disabled={chosen === null} onClick={() => setIndex((i) => i + 1)}>
              {index + 1 === QUESTIONS.length ? 'See result' : 'Next question'}
            </button>
          </div>
        </Card>
      )}
    </>
  );
}
