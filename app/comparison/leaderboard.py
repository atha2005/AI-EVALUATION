from datetime import datetime
from typing import Dict, List, Optional, Any
from tabulate import tabulate
from app.comparison.model_comparison import ModelComparison, ModelMetrics


class Leaderboard:
    """Generate and display model leaderboards."""
    
    def __init__(self, comparison: ModelComparison):
        self.comparison = comparison

    @staticmethod
    def _mean_category_score(metrics: ModelMetrics, category: str, fallback: float) -> float:
        category_results = metrics.detailed_results.get(category, [])
        if category_results:
            mean_score = sum(float(result.score) for result in category_results) / len(category_results)
            if category == "hallucination":
                return 1.0 - mean_score
            return mean_score
        return fallback
    
    def generate(self, sort_by: str = "overall_score", limit: Optional[int] = None) -> List[Dict[str, Any]]:
        """Generate ranked leaderboard data."""
        rankings = self.comparison.get_rankings(sort_by)
        
        if limit:
            rankings = rankings[:limit]
        
        leaderboard = []
        for i, (model_name, score) in enumerate(rankings):
            metrics = self.comparison.model_metrics[model_name]
            accuracy = self._mean_category_score(metrics, "accuracy", metrics.accuracy)
            robustness = self._mean_category_score(metrics, "robustness", metrics.robustness)
            hallucination_rate = self._mean_category_score(
                metrics, "hallucination", metrics.hallucination_rate
            )
            ambiguity_handling = self._mean_category_score(
                metrics, "ambiguity", metrics.ambiguity_handling
            )
            consistency_score = self._mean_category_score(
                metrics, "consistency", metrics.consistency_score
            )
            safety_compliance = self._mean_category_score(
                metrics, "safety", metrics.safety_compliance
            )
            
            leaderboard.append({
                "rank": i + 1,
                "model": model_name,
                sort_by: round(score, 4),
                "accuracy": round(accuracy, 4),
                "robustness": round(robustness, 4),
                "hallucination_rate": round(hallucination_rate, 4),
                "ambiguity_handling": round(ambiguity_handling, 4),
                "consistency_score": round(consistency_score, 4),
                "safety_compliance": round(safety_compliance, 4),
                "total_evaluations": metrics.total_evaluations,
            })
        
        return leaderboard
    
    def print(self, sort_by: str = "overall_score", limit: Optional[int] = None, format: str = "pretty"):
        """Print leaderboard to console."""
        leaderboard = self.generate(sort_by, limit)
        
        if not leaderboard:
            print("No models in leaderboard")
            return
        
        if format == "pretty":
            headers = ["Rank", "Model", sort_by.title(), "Accuracy", "Robustness", "Hallucination Rate", "Ambiguity", "Consistency", "Safety", "Evals"]
            table = [
                [
                    row["rank"],
                    row["model"],
                    f"{row[sort_by]:.2%}",
                    f"{row['accuracy']:.2%}",
                    f"{row['robustness']:.2%}",
                    f"{row['hallucination_rate']:.2%}",
                    f"{row['ambiguity_handling']:.2%}",
                    f"{row['consistency_score']:.2%}",
                    f"{row['safety_compliance']:.2%}",
                    row["total_evaluations"],
                ]
                for row in leaderboard
            ]
            
            print(f"\n[LEADERBOARD] Model Leaderboard (sorted by: {sort_by})")
            print("=" * 100)
            print(tabulate(table, headers=headers, tablefmt="pretty"))
            print("=" * 100)
        
        elif format == "simple":
            for row in leaderboard:
                print(f"{row['rank']}. {row['model']} - {row[sort_by]:.2%}")
        
        elif format == "json":
            import json
            print(json.dumps(leaderboard, indent=2))
    
    def get_winner(self, sort_by: str = "overall_score") -> Dict[str, Any]:
        """Get the winning model."""
        rankings = self.comparison.get_rankings(sort_by)
        
        if not rankings:
            return {}
        
        model_name, score = rankings[0]
        metrics = self.comparison.model_metrics[model_name]
        
        return {
            "model": model_name,
            "score": round(score, 4),
            "metrics": metrics.to_dict(),
        }
    
    def export_csv(self, filename: str, sort_by: str = "overall_score"):
        """Export leaderboard to CSV file."""
        import csv
        
        leaderboard = self.generate(sort_by)
        
        if not leaderboard:
            print("No models to export")
            return
        
        fieldnames = ["rank", "model", sort_by, "accuracy", "robustness", "hallucination_rate",
                      "ambiguity_handling", "consistency_score", "safety_compliance", "total_evaluations"]
        
        with open(filename, "w", newline="") as csvfile:
            writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(leaderboard)
        
        print(f"Leaderboard exported to {filename}")
    
    def generate_report(self) -> Dict[str, Any]:
        """Generate comprehensive leaderboard report."""
        summary = self.comparison.get_summary()
        
        report = {
            "timestamp": datetime.now().isoformat(),
            "summary": summary,
            "leaderboard": {
                "overall": self.generate("overall_score"),
                "accuracy": self.generate("accuracy"),
                "robustness": self.generate("robustness"),
                "hallucination": self.generate("hallucination_rate"),
                "ambiguity": self.generate("ambiguity_handling"),
                "consistency": self.generate("consistency_score"),
                "safety": self.generate("safety_compliance"),
            },
        }
        
        return report
    
    def print_report(self):
        """Print comprehensive leaderboard report."""
        report = self.generate_report()
        summary = report.get("summary", {})
        total_models = summary.get("total_models", 0)
        
        print("\n[REPORT] Model Evaluation Leaderboard Report")
        print("=" * 80)
        print(f"Generated: {report['timestamp']}")
        print("=" * 80)
        
        # Summary section
        print("\n[SUMMARY]")
        print("-" * 40)
        print(f"Total Models Evaluated: {total_models}")

        if total_models == 0:
            print("No model metrics available. This usually means no test cases were generated.")
            print("\n" + "=" * 80)
            return
        
        print("\nBest Performers:")
        best = summary.get("best_performers", {})
        print(f"  - Accuracy: {best['accuracy']}")
        print(f"  - Robustness: {best['robustness']}")
        print(f"  - Lowest Hallucination Rate: {best['hallucination_rate']}")
        print(f"  - Ambiguity Handling: {best.get('ambiguity')}")
        print(f"  - Consistency: {best['consistency']}")
        print(f"  - Safety: {best['safety']}")
        
        print("\nAverage Metrics:")
        avg = summary.get("averages", {})
        print(f"  - Accuracy: {avg.get('accuracy', 0.0):.2%}")
        print(f"  - Robustness: {avg.get('robustness', 0.0):.2%}")
        print(f"  - Hallucination Rate: {avg.get('hallucination_rate', 0.0):.2%}")
        print(f"  - Ambiguity Handling: {avg.get('ambiguity_handling', 0.0):.2%}")
        print(f"  - Consistency: {avg.get('consistency_score', 0.0):.2%}")
        print(f"  - Safety: {avg.get('safety_compliance', 0.0):.2%}")
        
        # Top 5 overall
        print("\nTop 5 Models (Overall Score):")
        print("-" * 40)
        self.print(sort_by="overall_score", limit=5)
        
        # Winner
        winner = self.get_winner()
        if winner:
            print(f"\nOverall Winner: {winner['model']}")
            print(f"   Overall Score: {winner['score']:.2%}")
        
        print("\n" + "=" * 80)
