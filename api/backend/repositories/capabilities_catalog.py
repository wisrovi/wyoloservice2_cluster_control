"""System capabilities catalog constants for NeuralForge Cluster Control."""

from typing import Any, Dict, List

CAPABILITIES_CATALOG: List[Dict[str, Any]] = [
    {
        "module_id": "XAI-01",
        "name": "Quantitative XAI Validator (Grad-CAM & Eigen-CAM)",
        "category": "Explainable AI (XAI)",
        "description": "Calculates pointing game accuracy, energy-in-box and saliency heatmaps for YOLO predictions.",
        "enabled": True,
        "research_tier": "Paper 1 (MLSys)",
    },
    {
        "module_id": "ADV-02",
        "name": "Adversarial Attack & Robustness Evaluator",
        "category": "Robustness & Security",
        "description": "Tests model vulnerability against FGSM, PGD, and Gaussian/Pepper image degradations.",
        "enabled": True,
        "research_tier": "Paper 2 (CVPR)",
    },
    {
        "module_id": "UNC-03",
        "name": "Uncertainty Quantifier (Monte Carlo Dropout)",
        "category": "Probabilistic ML",
        "description": "Estimates epistemic and aleatoric variance of confidence bounding boxes.",
        "enabled": True,
        "research_tier": "Paper 3 (NeurIPS)",
    },
    {
        "module_id": "DOM-04",
        "name": "Cross-Domain Generalizer & Shift Detector",
        "category": "Domain Adaptation",
        "description": "Measures distribution shift across datasets and predicts real-world deployment accuracy.",
        "enabled": True,
        "research_tier": "Paper 4 (ICML)",
    },
    {
        "module_id": "LAT-05",
        "name": "Latent Feature Representation Analyzer (t-SNE/UMAP)",
        "category": "Deep Metric Learning",
        "description": "Projects high-dimensional backbone embeddings into 2D/3D manifolds to detect cluster overlaps.",
        "enabled": True,
        "research_tier": "Paper 5 (ICCV)",
    },
    {
        "module_id": "PRO-06",
        "name": "Model Complexity & Edge Hardware Profiler",
        "category": "Model Compression",
        "description": "Calculates FLOPs, memory access cost (MACs), parameter size and latency for edge inference.",
        "enabled": True,
        "research_tier": "Paper 6 (ECCV)",
    },
    {
        "module_id": "LLM-07",
        "name": "Automated LLM Technical Reporter (OpenCode)",
        "category": "Automated Reporting",
        "description": "Executes local quantized LLMs to generate executive Word (.docx) and Markdown reports automatically.",
        "enabled": True,
        "research_tier": "Paper 7 (EMNLP)",
    },
    {
        "module_id": "LTX-08",
        "name": "LaTeX Scientific Manuscript Exporter",
        "category": "Scientific Publishing",
        "description": "Exports production-ready IEEE / Springer LaTeX tables and figure environments directly from runs.",
        "enabled": True,
        "research_tier": "Paper 7 (EMNLP)",
    },
]
