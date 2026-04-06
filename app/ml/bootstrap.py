from __future__ import annotations

from app.ml.service import model_service


def main() -> None:
    artifact_path = model_service.ensure_artifacts()
    print(f"ML artifacts ready at: {artifact_path}")


if __name__ == "__main__":
    main()
