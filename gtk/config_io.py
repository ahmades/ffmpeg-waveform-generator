import json


def load_config(path):
    """Load a JSON object from a UTF-8 configuration file.

    Args:
        path: Configuration filename to read.

    Returns:
        dict: Parsed configuration values.

    Raises:
        OSError: If the file cannot be read.
        json.JSONDecodeError: If the file does not contain valid JSON.
        ValueError: If the JSON value is not an object.
    """
    with open(path, encoding="utf-8") as config_file:
        values = json.load(config_file)
    if not isinstance(values, dict):
        raise ValueError("Configuration must be a JSON object.")
    return values


def save_config(path, values):
    """Write configuration values as indented UTF-8 JSON with a final newline.

    Args:
        path: Destination configuration filename.
        values: Configuration values to serialize.

    Returns:
        None.

    Raises:
        OSError: If the file cannot be written.
        TypeError: If the values cannot be serialized as JSON.
        ValueError: If the values contain an unsupported JSON number.
    """
    with open(path, "w", encoding="utf-8") as config_file:
        json.dump(values, config_file, indent=2)
        config_file.write("\n")
