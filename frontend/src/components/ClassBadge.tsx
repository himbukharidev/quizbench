import { memo } from 'react';
import { classTone } from '../lib/format';

export const ClassBadge = memo(function ClassBadge({
  predictedClass,
  className = '',
}: {
  predictedClass: string;
  className?: string;
}) {
  const tone = classTone(predictedClass);
  return (
    <span className={`class-badge class-badge--${tone} ${className}`}>
      <span className="class-badge__dot" aria-hidden="true" />
      {predictedClass}
    </span>
  );
});
