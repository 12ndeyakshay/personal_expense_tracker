// Draws the dashboard charts. The numbers were calculated by Django and are
// waiting in the page, inside <script id="chart-data">.
const data = JSON.parse(document.getElementById("chart-data").textContent);

// These two colors stay easy to tell apart for color-blind readers.
const INCOME_COLOR = "#257de0";
const EXPENSE_COLOR = "#f47230";

// "en-IN" groups digits the Indian way: ₹1,25,000.00
const exactMoney = new Intl.NumberFormat("en-IN", { style: "currency", currency: "INR" });
// Short form for the axes: ₹80K is 80 thousand, ₹1.5L is 1.5 lakh.
const shortMoney = new Intl.NumberFormat("en-IN", {
  style: "currency", currency: "INR", notation: "compact", maximumFractionDigits: 1,
});

// Amounts arrive as text ("850.00") to stay exact. Drawing needs real numbers.
const numbers = (rows, key) => rows.map((row) => Number(row[key]));
const labels = data.months.map((month) => month.label);

Chart.defaults.font.family = getComputedStyle(document.body).fontFamily;
Chart.defaults.color = "#52605c";
Chart.defaults.maintainAspectRatio = false;
if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
  Chart.defaults.animation = false;
}

const moneyAxis = {
  beginAtZero: true,
  border: { display: false },
  grid: { color: "#e7e7e7" },
  ticks: { maxTicksLimit: 6, callback: (value) => shortMoney.format(value) },
};
const plainAxis = {
  grid: { display: false },
  ticks: { maxRotation: 0, autoSkipPadding: 12 },
};
const barStyle = { maxBarThickness: 24, borderRadius: 4 };

function draw(id, config) {
  const canvas = document.getElementById(id);
  if (canvas) new Chart(canvas, config);
}

// 1. Monthly income and expenses (bars)
draw("monthly-chart", {
  type: "bar",
  data: {
    labels,
    datasets: [
      { label: "Income", data: numbers(data.months, "income"), backgroundColor: INCOME_COLOR, ...barStyle },
      { label: "Expenses", data: numbers(data.months, "expenses"), backgroundColor: EXPENSE_COLOR, ...barStyle },
    ],
  },
  options: {
    interaction: { mode: "index", intersect: false }, // Hovering shows both bars
    scales: { x: plainAxis, y: moneyAxis },
    plugins: {
      legend: { position: "bottom", labels: { boxWidth: 12, boxHeight: 12 } },
      tooltip: { callbacks: { label: (item) => `${item.dataset.label}: ${exactMoney.format(item.raw)}` } },
    },
  },
});

// 2. Income compared with expenses (two horizontal bars, amounts in the labels)
const totals = [Number(data.income), Number(data.expenses)];
draw("comparison-chart", {
  type: "bar",
  data: {
    labels: [
      ["Income", exactMoney.format(totals[0])],
      ["Expenses", exactMoney.format(totals[1])],
    ],
    datasets: [{ data: totals, backgroundColor: [INCOME_COLOR, EXPENSE_COLOR], ...barStyle }],
  },
  options: {
    indexAxis: "y",
    scales: { x: moneyAxis, y: { grid: { display: false } } },
    plugins: {
      legend: { display: false },
      tooltip: { callbacks: { title: (items) => items[0].label.split(",")[0], label: (item) => exactMoney.format(item.raw) } },
    },
  },
});

// 3. Expense trend (line)
draw("trend-chart", {
  type: "line",
  data: {
    labels: data.trend.map((point) => point.label),
    datasets: [{
      data: numbers(data.trend, "total"),
      borderColor: EXPENSE_COLOR,
      backgroundColor: `${EXPENSE_COLOR}1a`, // 1a = 10% visible
      pointBackgroundColor: EXPENSE_COLOR,
      borderWidth: 2,
      fill: true,
      // Dots only when there are few points; otherwise they hide the line.
      pointRadius: data.trend.length > 14 ? 0 : 4,
      pointHoverRadius: 5,
    }],
  },
  options: {
    interaction: { mode: "index", intersect: false },
    scales: { x: plainAxis, y: moneyAxis },
    plugins: {
      legend: { display: false },
      tooltip: { callbacks: { label: (item) => exactMoney.format(item.raw) } },
    },
  },
});

// 4. Expenses by category (doughnut)
draw("category-chart", {
  type: "doughnut",
  data: {
    labels: data.categories.map((category) => category.name),
    datasets: [{
      data: numbers(data.categories, "total"),
      backgroundColor: data.categories.map((category) => category.color),
      borderColor: "#fff",
      borderWidth: 2,
    }],
  },
  options: {
    cutout: "62%",
    plugins: {
      legend: { display: false }, // The table beside the chart is the legend
      tooltip: { callbacks: { label: (item) => exactMoney.format(item.raw) } },
    },
  },
});
