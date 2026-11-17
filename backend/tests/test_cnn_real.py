import pytest
from PIL import Image

from app.config import Settings
from app.models.types import CNN_LABELS

WEIGHTS_PATH = Settings(_env_file=None).cnn_weights_path


@pytest.mark.skipif(not WEIGHTS_PATH.is_file(), reason="CNN weights not found")
@pytest.mark.parametrize("tta", [False, True])
def test_real_cnn_predicts_known_class(sample_image: Image.Image, tta: bool) -> None:
    from app.models.cnn import CnnClassifier

    classifier = CnnClassifier(WEIGHTS_PATH, tta=tta)
    result = classifier.predict(sample_image)
    assert classifier.is_fake is False
    assert result.label in CNN_LABELS
    assert 0.0 <= result.confidence <= 1.0
    assert set(result.probabilities) == set(CNN_LABELS)
