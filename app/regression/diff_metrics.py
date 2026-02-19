class MetricDiff:

    @staticmethod
    def compare(old_results, new_results):
        diffs = []

        old_map = {r["test_id"]: r for r in old_results}
        new_map = {r["test_id"]: r for r in new_results}

        for test_id in old_map:
            if test_id not in new_map:
                continue

            old = old_map[test_id]
            new = new_map[test_id]

            diff = {
                "test_id": test_id,
                "metric": old["metric"],
                "old_score": old["score"],
                "new_score": new["score"],
                "delta": new["score"] - old["score"],
                "status": "improved" if new["score"] > old["score"]
                          else "regressed" if new["score"] < old["score"]
                          else "unchanged"
            }

            diffs.append(diff)

        return diffs
