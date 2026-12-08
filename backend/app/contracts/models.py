import unicodedata
from pathlib import PurePath
from typing import Annotated, Literal, Self
from uuid import UUID

from pydantic import (
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    SecretStr,
    StrictBool,
    StrictInt,
    StrictStr,
    field_validator,
    model_validator,
)
from pydantic.alias_generators import to_camel

Milliseconds = Annotated[StrictInt, Field(ge=0, le=9_007_199_254_740_991)]
Revision = Annotated[StrictInt, Field(ge=0, le=9_007_199_254_740_991)]
Position = Annotated[StrictInt, Field(ge=0, le=900_000)]


class WireModel(BaseModel):
    model_config = ConfigDict(
        alias_generator=to_camel, populate_by_name=True, extra="forbid", allow_inf_nan=False
    )


class InputModel(WireModel):
    model_config = ConfigDict(validate_by_alias=True, validate_by_name=False)


def plain_text(value: str) -> str:
    if any(unicodedata.category(char) in {"Cc", "Cf", "Cs"} for char in value):
        raise ValueError("Control characters are not allowed")
    return value.strip()


class CreateRoom(InputModel):
    display_name: Annotated[StrictStr, Field(min_length=1, max_length=32)]
    title: Annotated[StrictStr, Field(min_length=1, max_length=64)] = "Музыкальная комната"
    capacity: Annotated[StrictInt, Field(ge=2, le=10)] = 2
    moderated: StrictBool = False

    @field_validator("display_name", "title", mode="before")
    @classmethod
    def normalize_text(cls, value: object) -> object:
        return plain_text(value) if isinstance(value, str) else value


class PreviewInvite(InputModel):
    invite_token: Annotated[
        StrictStr, Field(min_length=43, max_length=43, pattern=r"^[A-Za-z0-9_-]+$")
    ]


class JoinRoom(PreviewInvite):
    display_name: Annotated[StrictStr, Field(min_length=1, max_length=32)]

    @field_validator("display_name", mode="before")
    @classmethod
    def normalize_text(cls, value: object) -> object:
        return plain_text(value) if isinstance(value, str) else value


class CloseRoom(InputModel):
    expected_playback_revision: Revision


class EmptyPayload(WireModel):
    pass


class SignIn(InputModel):
    email: EmailStr
    password: Annotated[SecretStr, Field(min_length=8, max_length=128)]


class SignUp(SignIn):
    display_name: Annotated[StrictStr, Field(min_length=1, max_length=32)]

    @field_validator("display_name", mode="before")
    @classmethod
    def normalize_name(cls, value: object) -> object:
        return plain_text(value) if isinstance(value, str) else value


class AccountProfile(WireModel):
    id: UUID
    email: EmailStr
    display_name: StrictStr
    initials: StrictStr


class AuthState(WireModel):
    user: AccountProfile | None


class AuthResult(WireModel):
    user: AccountProfile
    csrf_token: StrictStr


class AccountPassword(InputModel):
    password: Annotated[SecretStr, Field(min_length=8, max_length=128)]


class ListeningEntry(WireModel):
    track_id: UUID
    title: StrictStr
    artist: StrictStr
    played_at: Milliseconds


class AccountHistory(WireModel):
    items: list[ListeningEntry]


DJSource = Literal["mix", "room", "youtube", "soundcloud"]


class DJRequest(InputModel):
    message: Annotated[StrictStr, Field(max_length=500)] = ""
    # Where suggestions come from: the room's own library, songs to pull from YouTube or
    # SoundCloud, or both.
    source: DJSource = "mix"

    @field_validator("message")
    @classmethod
    def normalize_message(cls, value: str) -> str:
        return plain_text(value.replace("\r", " ").replace("\n", " ").replace("\t", " "))


class DJRoomTrack(WireModel):
    kind: Literal["roomTrack"]
    track_id: UUID
    title: StrictStr
    artist: StrictStr
    reason: StrictStr


class DJExternalTrack(WireModel):
    kind: Literal["external"]
    title: StrictStr
    artist: StrictStr
    reason: StrictStr
    # Album art from the music library that confirmed the song exists.
    cover_url: StrictStr | None = None


DJSuggestion = Annotated[DJRoomTrack | DJExternalTrack, Field(discriminator="kind")]


class DJResult(WireModel):
    reply: Annotated[StrictStr, Field(min_length=1, max_length=400)]
    suggestions: Annotated[list[DJSuggestion], Field(min_length=1, max_length=5)]


class PendingTransition(WireModel):
    type: Literal["play", "pause", "seek"]
    next_status: Literal["paused", "playing", "ended"]
    position_ms: Position
    effective_at_server_time_ms: Milliseconds
    track_id: UUID | None = None
    media_version: StrictStr | None = None


class Playback(WireModel):
    room_id: UUID
    epoch: UUID
    track_id: UUID | None
    media_version: StrictStr | None
    status: Literal["empty", "paused", "playing", "ended"]
    position_ms: Position
    anchor_server_time_ms: Milliseconds
    duration_ms: Position
    pending_transition: PendingTransition | None


class Readiness(WireModel):
    track_id: UUID
    media_version: Annotated[StrictStr, Field(min_length=1, max_length=128)]
    state: Literal["loading", "ready", "buffering", "autoplayBlocked", "error"]
    buffered_ahead_ms: Position
    autoplay_allowed: StrictBool


class Participant(WireModel):
    id: UUID
    display_name: StrictStr
    role: Literal["host", "listener"]
    connection_state: Literal["online", "offline", "connecting"]
    readiness: Readiness | None
    can_edit: StrictBool = False


class Room(WireModel):
    id: UUID
    title: StrictStr
    status: Literal["active", "closed", "expired"]
    capacity: Annotated[StrictInt, Field(ge=2, le=10)]
    expires_at: Milliseconds
    host_participant_id: UUID | None
    moderated: StrictBool = False


class TrackSuggestion(WireModel):
    id: UUID
    track_id: UUID
    participant_id: UUID
    display_name: Annotated[StrictStr, Field(min_length=1, max_length=32)]


class SuggestTrack(WireModel):
    track_id: UUID


class DecideSuggestion(WireModel):
    accept: StrictBool


class SendChat(InputModel):
    text: Annotated[StrictStr, Field(min_length=1, max_length=500)]

    @field_validator("text", mode="before")
    @classmethod
    def normalize_text(cls, value: object) -> object:
        return plain_text(value) if isinstance(value, str) else value


class ChatMessage(WireModel):
    id: UUID
    participant_id: UUID
    display_name: Annotated[StrictStr, Field(min_length=1, max_length=32)]
    text: Annotated[StrictStr, Field(min_length=1, max_length=500)]
    created_at: Milliseconds


class ChatHistory(WireModel):
    items: Annotated[list[ChatMessage], Field(max_length=100)]


class SetRating(InputModel):
    stars: Annotated[StrictInt, Field(ge=1, le=5)]


class RatingChanged(WireModel):
    track_id: UUID
    # Whole numbers only on the wire; the client divides total by count.
    total: Annotated[StrictInt, Field(ge=0, le=500_000)]
    count: Annotated[StrictInt, Field(ge=0, le=100_000)]


class RatingSummary(RatingChanged):
    mine: Annotated[StrictInt, Field(ge=1, le=5)] | None = None


class RatingList(WireModel):
    items: Annotated[list[RatingSummary], Field(max_length=500)]


class Playlist(WireModel):
    next_track_id: UUID | None = None
    suggestions: Annotated[list[TrackSuggestion], Field(max_length=20)] = Field(
        default_factory=list
    )
    track_ids: Annotated[list[UUID], Field(max_length=100)] = Field(default_factory=list)
    skipped_track_ids: Annotated[list[UUID], Field(max_length=100)] = Field(default_factory=list)
    repeat: Literal["off", "all", "one"] = "off"
    shuffle: StrictBool = False


BattleScore = Annotated[StrictInt, Field(ge=0, le=100)]


class BattleSinger(WireModel):
    participant_id: UUID
    display_name: StrictStr
    singing_score: BattleScore = 0
    turns_scored: Annotated[StrictInt, Field(ge=0, le=40)] = 0
    votes: Annotated[StrictInt, Field(ge=0)] = 0
    total: Annotated[StrictInt, Field(ge=0)] = 0


class BattleTurn(WireModel):
    singer_id: UUID
    start_ms: Position
    end_ms: Position
    score: BattleScore | None = None


class Battle(WireModel):
    """Karaoke battle: singers take turns on verses, the browser scores, the room votes."""

    id: UUID
    status: Literal["singing", "voting", "finished"]
    track_id: UUID
    singers: Annotated[list[BattleSinger], Field(min_length=2, max_length=4)]
    turns: Annotated[list[BattleTurn], Field(min_length=1, max_length=40)]
    voter_ids: list[UUID] = Field(default_factory=list)
    winner_id: UUID | None = None
    started_at: Milliseconds


class StartBattle(InputModel):
    track_id: UUID
    # Two to four singers; checked in the domain to keep the generated type a plain array.
    singer_ids: list[UUID]


class BattleTurnScore(InputModel):
    turn_index: Annotated[StrictInt, Field(ge=0, lt=40)]
    score: BattleScore


class BattleVote(InputModel):
    singer_id: UUID


class BattleStage(InputModel):
    stage: Literal["voting", "finished"]


class Snapshot(WireModel):
    room: Room
    participants: list[Participant]
    playback: Playback
    presence_seq: Revision
    playback_revision: Revision
    playlist: Playlist = Field(default_factory=Playlist)
    battle: Battle | None = None


class CreateRoomResult(WireModel):
    room_id: UUID
    participant_id: UUID
    invite_url: StrictStr
    expires_at: Milliseconds
    snapshot: Snapshot


class JoinRoomResult(WireModel):
    participant_id: UUID
    role: Literal["host", "listener"]
    snapshot: Snapshot


class PreviewResult(WireModel):
    moderated: StrictBool = False
    room_id: UUID
    title: StrictStr
    status: Literal["active", "closed", "expired"]
    participant_count: Annotated[StrictInt, Field(ge=0, le=10)]
    capacity: Annotated[StrictInt, Field(ge=2, le=10)]
    expires_at: Milliseconds


class InviteResult(WireModel):
    invite_url: StrictStr
    expires_at: Milliseconds


class ReserveUpload(InputModel):
    file_name: Annotated[StrictStr, Field(min_length=1, max_length=200)]
    content_type: Literal["audio/mpeg", "audio/wav", "audio/x-wav", "audio/mp4", "audio/x-m4a"]
    size_bytes: Annotated[StrictInt, Field(gt=0, le=50 * 1024 * 1024)]

    @field_validator("file_name", mode="before")
    @classmethod
    def safe_file_name(cls, value: object) -> object:
        if isinstance(value, str):
            value = plain_text(value)
            if "/" in value or "\\" in value:
                raise ValueError("Only a file name is allowed")
            if PurePath(value).suffix.lower() not in {".mp3", ".wav", ".m4a"}:
                raise ValueError("Only MP3, WAV and M4A files are supported")
        return value

    @model_validator(mode="after")
    def match_extension(self) -> Self:
        allowed = {
            ".mp3": {"audio/mpeg"},
            ".wav": {"audio/wav", "audio/x-wav"},
            ".m4a": {"audio/mp4", "audio/x-m4a"},
        }
        if self.content_type not in allowed[PurePath(self.file_name).suffix.lower()]:
            raise ValueError("File extension and content type disagree")
        return self


class CompleteUpload(InputModel):
    checksum: Annotated[StrictStr, Field(pattern=r"^[a-f0-9]{64}$")] | None = None


class Track(WireModel):
    id: UUID
    title: StrictStr
    artist: StrictStr
    duration_ms: Position | None
    status: Literal["uploading", "processing", "ready", "failed"]
    error_code: StrictStr | None = None
    media_version: StrictStr | None = None
    cover_url: StrictStr | None = None
    lyrics_url: StrictStr | None = None
    source_uri: StrictStr | None = None
    license_id: StrictStr | None = None
    license_uri: StrictStr | None = None


class LyricLine(WireModel):
    t: Annotated[StrictInt, Field(ge=0, le=900_000)]
    text: Annotated[StrictStr, Field(max_length=200)]


class Lyrics(WireModel):
    kind: Literal["synced", "plain"]
    source: Literal["lrc", "text", "embedded", "lrclib"]
    lines: Annotated[list[LyricLine], Field(max_length=600)] | None = None
    text: Annotated[StrictStr, Field(max_length=20_000)] | None = None


class Bootstrap(WireModel):
    csrf_token: StrictStr
    protocol_version: Literal[1] = 1
    limits: dict[str, StrictInt]


class TrackList(WireModel):
    items: list[Track]
    next_cursor: UUID | None = None


class LibraryTrack(WireModel):
    id: UUID
    title: StrictStr
    artist: StrictStr
    duration_ms: Position | None
    added_at: Milliseconds


class LibraryList(WireModel):
    items: list[LibraryTrack]


class AddLibraryTrack(InputModel):
    track_id: UUID


class ReserveUploadResult(WireModel):
    upload_id: UUID
    upload_url: StrictStr
    required_headers: dict[str, StrictStr]
    expires_at: Milliseconds


class CompleteUploadResult(WireModel):
    track_id: UUID
    status: Literal["processing"] = "processing"


SongSource = Literal["youtube", "soundcloud"]


class ImportTrack(InputModel):
    """A link to a song page or a free-text search query ("artist - title")."""

    query: Annotated[StrictStr, Field(min_length=2, max_length=500)]
    source: SongSource = "youtube"

    @field_validator("query", mode="before")
    @classmethod
    def normalize_text(cls, value: object) -> object:
        return plain_text(value) if isinstance(value, str) else value


class ImportTrackResult(WireModel):
    track_id: UUID
    status: Literal["uploading"] = "uploading"


class SongCandidate(WireModel):
    title: StrictStr
    artist: StrictStr
    duration_ms: StrictInt | None = None
    url: StrictStr
    thumbnail_url: StrictStr | None = None


class SongSearchResult(WireModel):
    items: list[SongCandidate]


class PlaybackURL(WireModel):
    url: StrictStr
    expires_at: Milliseconds
    media_version: StrictStr
    checksum: StrictStr
    content_type: StrictStr


class ValidationDetail(WireModel):
    field: StrictStr
    code: StrictStr


class ConflictDetail(WireModel):
    snapshot: Snapshot


class ErrorBody(WireModel):
    code: StrictStr
    message: StrictStr
    request_id: UUID
    details: list[ValidationDetail] | ConflictDetail | None = None


class HTTPError(WireModel):
    error: ErrorBody


class Health(WireModel):
    status: Literal["alive", "ready", "unavailable"]
    checks: dict[str, StrictBool] | None = None


class RoomSettings(InputModel):
    capacity: Annotated[StrictInt, Field(ge=2, le=10)]
    moderated: StrictBool


class EditorPermission(InputModel):
    can_edit: StrictBool


class PlayerAction(InputModel):
    expected_playback_revision: Revision
    action: Literal["next", "previous", "add", "remove", "move", "options"]
    track_id: UUID | None = None
    to_index: Annotated[StrictInt, Field(ge=0, le=99)] | None = None
    repeat: Literal["off", "all", "one"] | None = None
    shuffle: StrictBool | None = None


class AdmissionStatus(WireModel):
    status: Literal["pending", "approved", "admitted", "rejected", "cancelled", "expired", "none"]


class EntryResult(AdmissionStatus):
    membership: JoinRoomResult | None = None


class WaitingGuest(WireModel):
    id: UUID
    display_name: StrictStr
    requested_at: Milliseconds


class WaitingList(WireModel):
    items: list[WaitingGuest]


class AdmissionDecision(InputModel):
    admit: StrictBool


class MyRoom(WireModel):
    id: UUID
    title: StrictStr
    capacity: Annotated[StrictInt, Field(ge=2, le=10)]
    role: Literal["host", "listener"]


class MyRooms(WireModel):
    items: list[MyRoom]


class MemberAction(InputModel):
    action: Literal["transfer", "remove"]


UaFamily = Literal[
    "telegram",
    "vk",
    "whatsapp",
    "instagram",
    "chrome",
    "safari",
    "firefox",
    "edge",
    "opera",
    "yandex",
    "samsung",
    "other",
]


class InviteCopiedProps(InputModel):
    channel: Literal["copy", "share", "qr"]


class InviteCopiedEvent(InputModel):
    name: Literal["invite_copied"]
    props: InviteCopiedProps


class AudioUnlockedProps(InputModel):
    engine: Literal["decoded", "native"]
    ua_family: UaFamily


class AudioUnlockedEvent(InputModel):
    name: Literal["audio_unlocked"]
    props: AudioUnlockedProps


class PlaybackStartedProps(InputModel):
    track_id: UUID
    revision: Revision
    ms_since_command: Annotated[StrictInt, Field(ge=0, le=600_000)]


class PlaybackStartedEvent(InputModel):
    name: Literal["playback_started"]
    props: PlaybackStartedProps


class ReconnectResultProps(InputModel):
    ok: StrictBool
    duration_ms: Annotated[StrictInt, Field(ge=0, le=3_600_000)]


class ReconnectResultEvent(InputModel):
    name: Literal["reconnect_result"]
    props: ReconnectResultProps


ClientEvent = Annotated[
    InviteCopiedEvent | AudioUnlockedEvent | PlaybackStartedEvent | ReconnectResultEvent,
    Field(discriminator="name"),
]
