import Plotly from "plotly.js-dist-min";
import { useEffect, useRef } from "react";

export interface PlotProps {
  data: unknown[];
  layout?: Record<string, unknown>;
  className?: string;
}

/**
 * Thin declarative wrapper around plotly.react — mirrors how st.plotly_chart
 * mounted each figure (transparent backgrounds and margins live in the layout
 * objects passed from the page components, copied from the Python figures).
 */
export function Plot({ data, layout, className = "" }: PlotProps) {
  const ref = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    if (!ref.current) {
      return;
    }
    Plotly.react(ref.current, data, {
      autosize: true,
      ...layout,
    } as Record<string, unknown>);
  }, [data, layout]);

  useEffect(() => {
    const node = ref.current;
    return () => {
      if (node) {
        Plotly.purge(node);
      }
    };
  }, []);

  return <div ref={ref} className={`wo-plot ${className}`} />;
}
