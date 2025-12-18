"""
Tests for spec storage functionality.
"""

import json
import pytest
import tempfile
from pathlib import Path

import sys
sys.path.insert(0, str(__file__).rsplit('/tests', 1)[0])

from apps.content_host.schemas import (
    CarouselSpec,
    Brand,
    Goal,
    Slide,
    SpecStatus,
    SpecState,
)
from apps.content_host.storage import SpecStorage


class TestSpecStorage:
    """Tests for SpecStorage class."""

    @pytest.fixture
    def temp_storage(self):
        """Create a temporary storage instance."""
        with tempfile.TemporaryDirectory() as tmpdir:
            storage = SpecStorage(
                db_path=f"{tmpdir}/specs.db",
                output_dir=tmpdir
            )
            yield storage

    @pytest.fixture
    def sample_spec(self):
        """Create a sample CarouselSpec."""
        return CarouselSpec(
            brand=Brand.NOTORIOS,
            topic="Test topic for storage",
            goal=Goal.VIRAL,
            slides=[
                Slide(index=0, headline="Test headline", body="Test body content"),
                Slide(index=1, headline="Second slide", body="More content here"),
            ],
            caption="Test caption for Instagram post",
            cta="Learn more in bio",
            hashtags=["#test", "#storage"]
        )

    def test_save_and_retrieve(self, temp_storage, sample_spec):
        """Test saving and retrieving a spec."""
        # Save
        spec_id = temp_storage.save(sample_spec)
        assert spec_id == sample_spec.id

        # Retrieve
        retrieved = temp_storage.get(spec_id)
        assert retrieved is not None
        assert retrieved.id == sample_spec.id
        assert retrieved.brand == sample_spec.brand
        assert retrieved.topic == sample_spec.topic
        assert len(retrieved.slides) == 2

    def test_get_nonexistent(self, temp_storage):
        """Test retrieving a non-existent spec."""
        result = temp_storage.get("nonexistent-id")
        assert result is None

    def test_get_latest(self, temp_storage, sample_spec):
        """Test getting the latest spec."""
        # Initially empty
        assert temp_storage.get_latest() is None

        # Save one
        temp_storage.save(sample_spec)

        # Should return it
        latest = temp_storage.get_latest()
        assert latest is not None
        assert latest.id == sample_spec.id

    def test_get_latest_by_brand(self, temp_storage):
        """Test getting latest spec filtered by brand."""
        spec1 = CarouselSpec(
            brand=Brand.NOTORIOS,
            topic="Notorios topic",
            goal=Goal.VIRAL,
            slides=[Slide(index=0, headline="H", body="B")],
            caption="C",
            cta="CTA"
        )
        spec2 = CarouselSpec(
            brand=Brand.LEJUSTE,
            topic="Le Juste topic",
            goal=Goal.EDUCATIONAL,
            slides=[Slide(index=0, headline="H", body="B")],
            caption="C",
            cta="CTA"
        )

        temp_storage.save(spec1)
        temp_storage.save(spec2)

        # Get latest for Notorios
        latest_notorios = temp_storage.get_latest(brand="notorios")
        assert latest_notorios is not None
        assert latest_notorios.brand == Brand.NOTORIOS

        # Get latest for Le Juste
        latest_lejuste = temp_storage.get_latest(brand="lejuste")
        assert latest_lejuste is not None
        assert latest_lejuste.brand == Brand.LEJUSTE

    def test_list_specs(self, temp_storage):
        """Test listing specs."""
        # Save multiple specs
        for i in range(5):
            spec = CarouselSpec(
                brand=Brand.NOTORIOS,
                topic=f"Topic {i}",
                goal=Goal.VIRAL,
                slides=[Slide(index=0, headline="H", body="B")],
                caption="C",
                cta="CTA"
            )
            temp_storage.save(spec)

        # List all
        specs = temp_storage.list_specs()
        assert len(specs) == 5

        # List with limit
        specs_limited = temp_storage.list_specs(limit=3)
        assert len(specs_limited) == 3

    def test_list_specs_by_brand(self, temp_storage):
        """Test listing specs filtered by brand."""
        for brand in [Brand.NOTORIOS, Brand.NOTORIOS, Brand.LEJUSTE]:
            spec = CarouselSpec(
                brand=brand,
                topic="Topic",
                goal=Goal.VIRAL,
                slides=[Slide(index=0, headline="H", body="B")],
                caption="C",
                cta="CTA"
            )
            temp_storage.save(spec)

        notorios_specs = temp_storage.list_specs(brand="notorios")
        assert len(notorios_specs) == 2

        lejuste_specs = temp_storage.list_specs(brand="lejuste")
        assert len(lejuste_specs) == 1

    def test_update_status(self, temp_storage, sample_spec):
        """Test updating spec status."""
        temp_storage.save(sample_spec)

        # Update status
        temp_storage.update_status(sample_spec.id, SpecStatus.PUBLISHED)

        # Check it was updated
        specs = temp_storage.list_specs()
        assert specs[0]["status"] == "published"

    def test_save_and_get_state(self, temp_storage, sample_spec):
        """Test saving and retrieving spec state."""
        temp_storage.save(sample_spec)

        # Save state
        state = SpecState(
            spec_id=sample_spec.id,
            status=SpecStatus.COMPLETED,
            figma_node_ids=["node1", "node2", "node3"]
        )
        temp_storage.save_state(state)

        # Get state
        retrieved_state = temp_storage.get_state(sample_spec.id)
        assert retrieved_state is not None
        assert retrieved_state.status == SpecStatus.COMPLETED
        assert len(retrieved_state.figma_node_ids) == 3

    def test_delete(self, temp_storage, sample_spec):
        """Test deleting a spec."""
        temp_storage.save(sample_spec)

        # Verify it exists
        assert temp_storage.get(sample_spec.id) is not None

        # Delete
        result = temp_storage.delete(sample_spec.id)
        assert result is True

        # Verify it's gone
        assert temp_storage.get(sample_spec.id) is None

    def test_delete_nonexistent(self, temp_storage):
        """Test deleting a non-existent spec."""
        result = temp_storage.delete("nonexistent-id")
        assert result is False

    def test_json_file_created(self, temp_storage, sample_spec):
        """Test that JSON file is created on save."""
        temp_storage.save(sample_spec)

        # Check file exists
        expected_path = Path(temp_storage.output_dir) / f"{sample_spec.brand.value}_{sample_spec.id}.json"
        assert expected_path.exists()

        # Check content
        with open(expected_path, "r") as f:
            data = json.load(f)
        assert data["id"] == sample_spec.id
        assert data["topic"] == sample_spec.topic
