import { useEffect, useRef } from "react";
import {
  ArcElement,
  BarElement,
  CategoryScale,
  Chart,
  DoughnutController,
  Filler,
  Legend,
  LineElement,
  LinearScale,
  PointElement,
  BarController,
  LineController,
  Tooltip,
} from "chart.js";

Chart.register(
  ArcElement,
  BarElement,
  CategoryScale,
  DoughnutController,
  Filler,
  Legend,
  LineElement,
  LinearScale,
  PointElement,
  BarController,
  LineController,
  Tooltip
);

const GRID = "rgba(148, 163, 184, 0.1)";
const TICK = "#94A3B8";

export default function ChartCanvas({ type = "bar", labels = [], datasets = [], height = 260, options = {} }) {
  const canvasRef = useRef(null);
  const chartRef = useRef(null);

  useEffect(() => {
    if (!canvasRef.current) return undefined;
    chartRef.current?.destroy();

    const isCircular = type === "doughnut" || type === "pie";
    chartRef.current = new Chart(canvasRef.current, {
      type,
      data: { labels, datasets },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        animation: { duration: 550 },
        plugins: {
          legend: {
            display: datasets.length > 1 || isCircular,
            position: "bottom",
            labels: { color: TICK, boxWidth: 10, boxHeight: 10, usePointStyle: true, padding: 16 },
          },
          tooltip: {
            backgroundColor: "#121D33",
            borderColor: "rgba(148,163,184,0.2)",
            borderWidth: 1,
            titleColor: "#F8FAFC",
            bodyColor: "#CBD5E1",
            padding: 10,
          },
        },
        scales: isCircular
          ? undefined
          : {
              x: { grid: { color: GRID, drawBorder: false }, ticks: { color: TICK } },
              y: {
                beginAtZero: true,
                grid: { color: GRID, drawBorder: false },
                ticks: { color: TICK, precision: 0 },
              },
            },
        ...options,
      },
    });

    return () => {
      chartRef.current?.destroy();
      chartRef.current = null;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [type, height, JSON.stringify(labels), JSON.stringify(datasets)]);

  return (
    <div style={{ height }}>
      <canvas ref={canvasRef} />
    </div>
  );
}
