import { Link } from 'react-router-dom';
import { EmptyState } from '../components/Feedback';
import { FileIcon } from '../components/Icons';
import { useDocumentTitle } from '../hooks/useDocumentTitle';

export default function NotFoundPage() {
  useDocumentTitle('Page not found — Quizbench');
  return (
    <div className="not-found">
      <EmptyState
        icon={<FileIcon size={24} />}
        title="This page is not here"
        action={
          <Link to="/" className="btn btn--primary">
            Back to desk
          </Link>
        }
      >
        The address may be wrong or the page may have moved.
      </EmptyState>
    </div>
  );
}
