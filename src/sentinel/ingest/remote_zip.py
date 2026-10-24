"""Read a ZIP file on a web server without downloading it, using HTTP range requests.

A ZIP keeps its table of contents (the "central directory") at the end of the file. Reading
just that tells us every member's name, size and byte offset, so one 2–4 GB monthly accounts
archive costs ~30 MB to index, and any single document can then be fetched with one small
range request.
"""

from __future__ import annotations

import io
import struct
import zipfile
import zlib
from dataclasses import dataclass

from sentinel.ingest.http import PoliteClient

LOCAL_HEADER = struct.Struct("<4sHHHHHIIIHH")  # 30 bytes
LOCAL_SIGNATURE = b"PK\x03\x04"
EXTRA_SLACK = 512  # local "extra" fields can differ from the central directory's


class _RangeFile(io.RawIOBase):
    """The minimal file interface ``zipfile`` needs, backed by range requests."""

    def __init__(self, client: PoliteClient, url: str) -> None:
        self.client, self.url, self.pos = client, url, 0
        self.length = client.size(url)

    def seekable(self) -> bool:
        return True

    def readable(self) -> bool:
        return True

    def tell(self) -> int:
        return self.pos

    def seek(self, offset: int, whence: int = 0) -> int:
        base = {0: 0, 1: self.pos, 2: self.length}[whence]
        self.pos = base + offset
        return self.pos

    def read(self, size: int = -1) -> bytes:
        if size < 0:
            size = self.length - self.pos
        if size == 0 or self.pos >= self.length:
            return b""
        end = min(self.pos + size, self.length) - 1
        data = self.client.read_range(self.url, self.pos, end)
        self.pos += len(data)
        return data


@dataclass(frozen=True)
class Member:
    name: str
    offset: int  # byte offset of the member's local header
    compressed_size: int
    size: int
    method: int  # 0 = stored, 8 = deflate


def list_members(client: PoliteClient, url: str) -> list[Member]:
    with zipfile.ZipFile(_RangeFile(client, url)) as archive:
        return [
            Member(i.filename, i.header_offset, i.compress_size, i.file_size, i.compress_type)
            for i in archive.infolist()
            if not i.is_dir()
        ]


def decode_member(blob: bytes, member: Member) -> bytes:
    """Bytes of one member from a range that starts at its local header."""
    header = LOCAL_HEADER.unpack_from(blob)
    if header[0] != LOCAL_SIGNATURE:
        raise ValueError(f"no local header at offset {member.offset} for {member.name}")
    name_len, extra_len = header[9], header[10]
    start = LOCAL_HEADER.size + name_len + extra_len
    data = blob[start : start + member.compressed_size]
    if len(data) < member.compressed_size:
        raise ValueError(f"short read for {member.name}")
    if member.method == zipfile.ZIP_STORED:
        return data
    if member.method == zipfile.ZIP_DEFLATED:
        return zlib.decompress(data, -15)
    raise ValueError(f"unsupported compression {member.method} for {member.name}")


def read_member(client: PoliteClient, url: str, member: Member) -> bytes:
    end = member.offset + LOCAL_HEADER.size + len(member.name) + EXTRA_SLACK
    blob = client.read_range(url, member.offset, end + member.compressed_size)
    return decode_member(blob, member)
