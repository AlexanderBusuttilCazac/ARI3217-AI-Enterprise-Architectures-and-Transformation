from prometheus_client import Counter, Histogram


PREDICTIONS = Counter(
	"predictions",
	"Number of predictions served",
)

LATENCY = Histogram(
	"prediction_latency_seconds",
	"Time taken to answer a prediction request",
)

INPUTS = Histogram(
	"prediction_input",
	"Input values received (here: days the as-of date is after the data snapshot, 0 if it is not)",
	buckets=[0, 30, 60, 90, 120, 180, 270, 365, 540, 730],
)