import tempfile
import os

import yaml

from daily_brief.config import load_config


class TestConfig:
    def test_load_defaults(self):
        config = load_config()
        assert "services" in config
        assert "credentials_file" in config
        assert "_config_dir" in config

    def test_load_custom_path(self):
        with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
            f.write("services:\n  gmail: false\n")
            f.flush()
            config = load_config(f.name)
            assert config["services"]["gmail"] is False
            os.unlink(f.name)

    def test_merge_local(self):
        with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as base:
            base.write("services:\n  gmail: true\ngmail:\n  days_back: 2\n")
            base.flush()

        local_path = base.name.replace(".yaml", ".local.yaml")
        with open(local_path, "w") as lf:
            lf.write("gmail:\n  days_back: 5\n")

        config = load_config(base.name)
        assert config["gmail"]["days_back"] == 5
        assert config["services"]["gmail"] is True

        os.unlink(base.name)
        os.unlink(local_path)

    def test_deep_merge_nested(self):
        with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as base:
            base.write("output:\n  style: auto\n  day_split: true\n")
            base.flush()

        local_path = base.name.replace(".yaml", ".local.yaml")
        with open(local_path, "w") as lf:
            lf.write("output:\n  style: plain\n")

        config = load_config(base.name)
        assert config["output"]["style"] == "plain"
        assert config["output"]["day_split"] is True

        os.unlink(base.name)
        os.unlink(local_path)
