import { Cell, Pie, PieChart, Tooltip } from "recharts";

const grays = [1, 2, 3, 4, 5].map((n) => `var(--chart-${n})`);
const shade = (_: unknown, i: number) => (
  <Cell key={i} fill={grays[i % grays.length]} />
);

const data01 = [
  { name: "Group A", value: 400 },
  { name: "Group B", value: 300 },
  { name: "Group C", value: 300 },
  { name: "Group D", value: 200 },
];
const data02 = [
  { name: "A1", value: 100 },
  { name: "A2", value: 300 },
  { name: "B1", value: 100 },
  { name: "B2", value: 80 },
  { name: "B3", value: 40 },
  { name: "B4", value: 30 },
  { name: "B5", value: 50 },
  { name: "C1", value: 100 },
  { name: "C2", value: 200 },
  { name: "D1", value: 150 },
  { name: "D2", value: 50 },
];

export default function RechartsTestPage() {
  return (
    <div className="flex flex-col gap-6 px-4 py-6 md:px-8 md:py-10">
      <h1 className="font-serif text-3xl tracking-tight">Recharts Test</h1>
      <PieChart
        style={{ width: "100%", height: "100%", maxWidth: "500px", maxHeight: "80vh", aspectRatio: 1 }}
        responsive
      >
        <Pie data={data01} dataKey="value" cx="50%" cy="50%" outerRadius="50%" stroke="var(--background)">
          {data01.map(shade)}
        </Pie>
        <Pie data={data02} dataKey="value" cx="50%" cy="50%" innerRadius="60%" outerRadius="80%" stroke="var(--background)" label>
          {data02.map(shade)}
        </Pie>
        <Tooltip
          contentStyle={{
            background: "var(--popover)",
            color: "var(--popover-foreground)",
            border: "1px solid var(--border)",
            borderRadius: 8,
          }}
        />
      </PieChart>
    </div>
  );
}
