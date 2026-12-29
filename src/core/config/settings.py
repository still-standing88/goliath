import copy

from core.config.db import SqliteKeyValueStore
from core.constance.setings_dict import DEFAULT_SETTINGS
from core.util.functions import deep_merge


class Settings:
    """App settings, persisted in SQLite (~/.goliath/goliath.db).

    Same get/set/save/load/reset_to_defaults/get_category/get_all/set_all
    shape the rest of the app (and the old XPad settings dialog code this
    was adapted from) already expects -- only the storage backend changed,
    per the task brief's "settings stored in SQLite" requirement.
    """

    _instance = None

    @classmethod
    def get_instance(cls):
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def __init__(self):
        self._store = SqliteKeyValueStore("settings")
        self._data = copy.deepcopy(DEFAULT_SETTINGS)
        self.load()

    def get(self, category, key, default=None):
        cat = self._data.get(category, {})
        return cat.get(key, default)

    def set(self, category, key, value):
        if category not in self._data:
            self._data[category] = {}
        self._data[category][key] = value

    def apply(self):
        pass

    def save(self):
        self._store.set_all(self._data)

    def load(self):
        loaded = self._store.get_all()
        if loaded:
            self._data = deep_merge(copy.deepcopy(DEFAULT_SETTINGS), loaded)

    def reset_to_defaults(self):
        self._data = copy.deepcopy(DEFAULT_SETTINGS)
        self.save()

    def get_category(self, category):
        return copy.deepcopy(self._data.get(category, {}))

    def get_all(self):
        return copy.deepcopy(self._data)

    def set_all(self, data):
        self._data = copy.deepcopy(data)
