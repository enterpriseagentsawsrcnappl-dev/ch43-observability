import { fireEvent, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import { QUESTIONS } from '../content/quizzes';
import { renderAt } from '../test/render';
import { LearnPage } from './LearnPage';

describe('LearnPage (Check My Understanding)', () => {
  it('shows one question at a time and scores the answers', () => {
    renderAt(<LearnPage />, '/learn');
    expect(screen.getByText(`Question 1 of ${QUESTIONS.length}`)).toBeInTheDocument();

    for (const q of QUESTIONS) {
      expect(screen.getByText(q.question)).toBeInTheDocument();
      fireEvent.click(optionButton(q.options[q.correct]));
      expect(document.querySelector('.explain')).toHaveTextContent('Correct.');
      fireEvent.click(screen.getByRole('button', { name: /next question|see result/i }));
    }
    expect(screen.getByText(`${QUESTIONS.length} / ${QUESTIONS.length}`)).toBeInTheDocument();
  });

  it('marks a wrong answer and offers the explanation', () => {
    renderAt(<LearnPage />, '/learn');
    const q = QUESTIONS[0];
    const wrong = (q.correct + 1) % q.options.length;
    fireEvent.click(optionButton(q.options[wrong]));
    expect(document.querySelector('.explain')).toHaveTextContent('Not quite.');
    expect(document.querySelector('.explain')).toHaveTextContent(q.explanation);
  });
});

function optionButton(text: string): HTMLElement {
  return screen.getByText(text).closest('button') as HTMLElement;
}
