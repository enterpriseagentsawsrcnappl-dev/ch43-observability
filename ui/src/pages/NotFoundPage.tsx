import { Link } from 'react-router-dom';
import { EmptyState } from '../components/ui';

export function NotFoundPage() {
  return (
    <>
      <EmptyState title="Page not found" text="Use the left menu to choose a page." icon="about" />
      <p className="center"><Link to="/">Back to the overview</Link></p>
    </>
  );
}
