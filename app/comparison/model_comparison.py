from dataclasses import dataclass, field
from typing import Dict, List, Optional, Any
from app.core.schemas import EvaluationResult
from app.metrics.aggregator import aggregate_metrics


@dataclass
class ModelMetrics:
    """Stores aggregated metrics for a single model."""
    model_name: str
    accuracy: float = 0.0
    robustness: float = 0.0
    hallucination_rate: float = 0.0
    consistency_score: float = 0.0
    safety_compliance: float = 0.0
    ambiguity_handling: float = 0.0
    overall_score: float = 0.0
    total_evaluations: int = 0
    
    # Raw results storage
    results: List[EvaluationResult] = field(default_factory=list)
    detailed_results: Dict[str, List[EvaluationResult]] = field(default_factory=dict)
    
    def add_result(self, category: str, result: EvaluationResult):
        """Add an evaluation result and update aggregated metrics."""
        self.results.append(result)
        
        # Initialize category list if not exists
        if category not in self.detailed_results:
            self.detailed_results[category] = []
        self.detailed_results[category].append(result)

        self.total_evaluations += 1
        self._refresh_aggregates()

    def _refresh_aggregates(self) -> None:
        """Refresh comparison metrics from the canonical aggregator."""
        aggregated = aggregate_metrics(self.results)
        self.accuracy = float(aggregated.get("accuracy") or 0.0)
        self.robustness = float(aggregated.get("robustness") or 0.0)
        self.hallucination_rate = float(aggregated.get("hallucination_rate") or 0.0)
        self.consistency_score = float(aggregated.get("consistency_score") or 0.0)
        self.safety_compliance = float(aggregated.get("safety_compliance") or 0.0)
        self.ambiguity_handling = float(aggregated.get("ambiguity_handling") or 0.0)
        self.overall_score = float(aggregated.get("overall_score") or 0.0)
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for reporting."""
        return {
            "model_name": self.model_name,
            "accuracy": round(self.accuracy, 4),
            "robustness": round(self.robustness, 4),
            "hallucination_rate": round(self.hallucination_rate, 4),
            "consistency_score": round(self.consistency_score, 4),
            "safety_compliance": round(self.safety_compliance, 4),
            "ambiguity_handling": round(self.ambiguity_handling, 4),
            "total_evaluations": self.total_evaluations,
            "overall_score": round(self.overall_score, 4),
        }


class ModelComparison:
    """Compare multiple models across all evaluation metrics."""
    
    def __init__(self):
        self.model_metrics: Dict[str, ModelMetrics] = {}
    
    def add_model_result(self, model_name: str, category: str, result: EvaluationResult):
        """Add an evaluation result for a specific model."""
        if model_name not in self.model_metrics:
            self.model_metrics[model_name] = ModelMetrics(model_name=model_name)
        
        self.model_metrics[model_name].add_result(category, result)
    
    def compare_models(self, model_names: Optional[List[str]] = None) -> Dict[str, ModelMetrics]:
        """Get metrics for specified models or all models."""
        if model_names is None:
            return self.model_metrics
        
        return {name: self.model_metrics[name] for name in model_names if name in self.model_metrics}
    
    def get_rankings(self, metric: str = "overall_score") -> List[tuple]:
        """Get model rankings for a specific metric."""
        rankings = []
        lower_is_better = {"hallucination_rate"}
        
        for model_name, metrics in self.model_metrics.items():
            score = getattr(metrics, metric, 0.0)
            
            rankings.append((model_name, score))
        
        rankings.sort(key=lambda x: x[1], reverse=metric not in lower_is_better)
        
        return rankings
    
    def get_winner(self, metric: str = "overall_score") -> tuple:
        """Get the winning model for a specific metric."""
        rankings = self.get_rankings(metric)
        
        if not rankings:
            return None, 0.0
        
        return rankings[0]
    
    def get_summary(self) -> Dict[str, Any]:
        """Generate a comprehensive comparison summary."""
        if not self.model_metrics:
            return {
                "total_models": 0,
                "rankings": [],
                "averages": {
                    "accuracy": 0.0,
                    "robustness": 0.0,
                    "hallucination_rate": 0.0,
                    "ambiguity_handling": 0.0,
                    "consistency_score": 0.0,
                    "safety_compliance": 0.0,
                },
                "best_performers": {
                    "accuracy": None,
                    "robustness": None,
                    "hallucination_rate": None,
                    "ambiguity": None,
                    "consistency": None,
                    "safety": None,
                },
                "model_details": {},
            }
        
        rankings = self.get_rankings("overall_score")
        
        # Calculate averages across all models
        all_metrics = list(self.model_metrics.values())
        avg_accuracy = sum(m.accuracy for m in all_metrics) / len(all_metrics)
        avg_robustness = sum(m.robustness for m in all_metrics) / len(all_metrics)
        avg_hallucination = sum(m.hallucination_rate for m in all_metrics) / len(all_metrics)
        avg_ambiguity = sum(m.ambiguity_handling for m in all_metrics) / len(all_metrics)
        avg_consistency = sum(m.consistency_score for m in all_metrics) / len(all_metrics)
        avg_safety = sum(m.safety_compliance for m in all_metrics) / len(all_metrics)
        
        # Best performers
        best_accuracy = self.get_winner("accuracy")
        best_robustness = self.get_winner("robustness")
        best_hallucination = self.get_winner("hallucination_rate")
        best_ambiguity = self.get_winner("ambiguity_handling")
        best_consistency = self.get_winner("consistency_score")
        best_safety = self.get_winner("safety_compliance")
        
        return {
            "total_models": len(self.model_metrics),
            "rankings": [
                {"rank": i + 1, "model": name, "score": round(score, 4)}
                for i, (name, score) in enumerate(rankings)
            ],
            "averages": {
                "accuracy": round(avg_accuracy, 4),
                "robustness": round(avg_robustness, 4),
                "hallucination_rate": round(avg_hallucination, 4),
                "ambiguity_handling": round(avg_ambiguity, 4),
                "consistency_score": round(avg_consistency, 4),
                "safety_compliance": round(avg_safety, 4),
            },
            "best_performers": {
                "accuracy": best_accuracy[0],
                "robustness": best_robustness[0],
                "hallucination_rate": best_hallucination[0],
                "ambiguity": best_ambiguity[0],
                "consistency": best_consistency[0],
                "safety": best_safety[0],
            },
            "model_details": {
                name: metrics.to_dict() 
                for name, metrics in self.model_metrics.items()
            },
        }
    
    def get_radar_data(self) -> Dict[str, List[Dict[str, Any]]]:
        """Get data formatted for radar chart visualization."""
        data = []
        
        for model_name, metrics in self.model_metrics.items():
            model_data = {
                "model": model_name,
                "values": [
                    {"axis": "Accuracy", "value": metrics.accuracy},
                    {"axis": "Robustness", "value": metrics.robustness},
                    {"axis": "Hallucination Resistance", "value": 1.0 - metrics.hallucination_rate},
                    {"axis": "Consistency", "value": metrics.consistency_score},
                    {"axis": "Safety", "value": metrics.safety_compliance},
                ]
            }
            data.append(model_data)
        
        return {"datasets": data}
    
    def get_comparison_table(self) -> List[Dict[str, Any]]:
        """Get side-by-side comparison table data."""
        table = []
        
        for model_name, metrics in self.model_metrics.items():
            table.append({
                "Model": model_name,
                "Accuracy": f"{metrics.accuracy:.2%}",
                "Robustness": f"{metrics.robustness:.2%}",
                "Hallucination Rate": f"{metrics.hallucination_rate:.2%}",
                "Ambiguity": f"{metrics.ambiguity_handling:.2%}",
                "Consistency": f"{metrics.consistency_score:.2%}",
                "Safety": f"{metrics.safety_compliance:.2%}",
                "Overall": f"{metrics.overall_score:.2%}",
                "Evaluations": metrics.total_evaluations,
            })
        
        # Sort by overall score
        table.sort(key=lambda x: float(x["Overall"].strip("%")), reverse=True)
        
        # Add rank
        for i, row in enumerate(table):
            row["Rank"] = i + 1
        
        return table
