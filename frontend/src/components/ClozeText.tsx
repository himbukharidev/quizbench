import { memo } from 'react';

export const ClozeText = memo(function ClozeText({ text }: { text: string }) {
  if (!/_{2,}/.test(text)) return <>{text}</>;
  const parts = text.split(/(_{2,})/g);
  return (
    <>
      {parts.map((part, index) =>
        /^_{2,}$/.test(part) ? (
          <span key={index} className="cloze-blank">
            <span className="sr-only">blank</span>
          </span>
        ) : (
          <span key={index}>{part}</span>
        ),
      )}
    </>
  );
});
