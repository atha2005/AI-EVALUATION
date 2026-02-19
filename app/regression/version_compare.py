class RegressionComparator:
    def __init__(self, report_v1, report_v2):
        self.v1 = report_v1
        self.v2 = report_v2

    def compare(self):
        v1_results = {r["test_id"]: r for r in self.v1["results"]}
        v2_results = {r["test_id"]: r for r in self.v2["results"]}

        deltas = []

        for test_id in v2_results:
            if test_id in v1_results:
                old = v1_results[test_id]["score"]
                new = v2_results[test_id]["score"]
                deltas.append({
                    "test_id": test_id,
                    "metric": v2_results[test_id]["metric"],
                    "v1_score": old,
                    "v2_score": new,
                    "delta": new - old,
                    "improved": new > old,
                    "regressed": new < old
                })

        return deltas
