"""Stand-ins for the parts of tidalapi that the jobs use."""

from types import SimpleNamespace

import tidalapi


def track(track_id: int, name: str = "Song", artist: str = "Band", album: str = "Album"):
    result = tidalapi.Track.__new__(tidalapi.Track)
    result.id = track_id
    result.name = name
    result.artist = SimpleNamespace(name=artist)
    result.artists = [result.artist]
    result.album = SimpleNamespace(name=album)
    result.version = None
    result.track_num = 1
    result.available = True
    return result


class Playlist:
    """A playlist held in memory, with ways to misbehave."""

    num_videos = 0

    def __init__(self, ids, page_size=2, count=None, lose_added=0, remove_works=True):
        self.ids = list(ids)
        self.page_size = page_size
        self.count = count
        self.lose_added = lose_added
        self.remove_works = remove_works

    def get_tracks_count(self):
        return len(self.ids) if self.count is None else self.count

    def tracks(self, offset=0):
        return [track(int(i)) for i in self.ids[offset : offset + self.page_size]]

    def add(self, ids, allow_duplicates=False):
        assert allow_duplicates
        self.ids += ids[: len(ids) - self.lose_added]

    def remove_by_indices(self, indices):
        if self.remove_works:
            self.ids = [t for i, t in enumerate(self.ids) if i not in indices]
        return self.remove_works
