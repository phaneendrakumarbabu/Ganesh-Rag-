import React from 'react';
import katex from 'katex';

interface KatexRendererProps {
  math: string;
  block?: boolean;
}

export const KatexRenderer: React.FC<KatexRendererProps> = ({ math, block = false }) => {
  const html = React.useMemo(() => {
    try {
      return katex.renderToString(math, {
        displayMode: block,
        throwOnError: false,
      });
    } catch {
      return math;
    }
  }, [math, block]);

  return (
    <span
      className={block ? 'my-2 block overflow-x-auto text-center' : 'inline-block px-1'}
      dangerouslySetInnerHTML={{ __html: html }}
    />
  );
};
