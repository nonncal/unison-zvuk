/* Types from the versioned JSON Schema. */

export type HTTPMessage =
  | Bootstrap
  | SignIn
  | SignUp
  | AccountPassword
  | AuthState
  | AuthResult
  | AccountHistory
  | LibraryList
  | AddLibraryTrack
  | DJRequest
  | DJResult
  | CreateRoom
  | CreateRoomResult
  | PreviewInvite
  | PreviewResult
  | JoinRoom
  | JoinRoomResult
  | CloseRoom
  | Snapshot
  | InviteResult
  | ReserveUpload
  | ReserveUploadResult
  | CompleteUpload
  | CompleteUploadResult
  | Track
  | Lyrics
  | SendChat
  | ChatMessage
  | ChatHistory
  | SetRating
  | RatingSummary
  | RatingList
  | TrackList
  | PlaybackURL
  | HTTPError
  | RoomSettings
  | EditorPermission
  | PlayerAction
  | AdmissionStatus
  | EntryResult
  | WaitingList
  | AdmissionDecision
  | MyRooms
  | MemberAction
  | ImportTrack
  | ImportTrackResult
  | SongSearchResult
  | Battle
  | StartBattle
  | BattleTurnScore
  | BattleVote
  | BattleStage
  | InviteCopiedEvent
  | AudioUnlockedEvent
  | PlaybackStartedEvent
  | ReconnectResultEvent;
export type Csrftoken = string;
export type Protocolversion = 1;
export type Email = string;
export type Password = string;
export type Email1 = string;
export type Password1 = string;
export type Displayname = string;
export type Password2 = string;
export type Id = string;
export type Email2 = string;
export type Displayname1 = string;
export type Initials = string;
export type Csrftoken1 = string;
export type Trackid = string;
export type Title = string;
export type Artist = string;
export type Playedat = number;
export type Items = ListeningEntry[];
export type Id1 = string;
export type Title1 = string;
export type Artist1 = string;
export type Durationms = number | null;
export type Addedat = number;
export type Items1 = LibraryTrack[];
export type Trackid1 = string;
export type Message = string;
export type Source = "mix" | "room" | "youtube" | "soundcloud";
export type Reply = string;
/**
 * @minItems 1
 * @maxItems 5
 */
export type Suggestions =
  | [DJRoomTrack | DJExternalTrack]
  | [DJRoomTrack | DJExternalTrack, DJRoomTrack | DJExternalTrack]
  | [DJRoomTrack | DJExternalTrack, DJRoomTrack | DJExternalTrack, DJRoomTrack | DJExternalTrack]
  | [
      DJRoomTrack | DJExternalTrack,
      DJRoomTrack | DJExternalTrack,
      DJRoomTrack | DJExternalTrack,
      DJRoomTrack | DJExternalTrack
    ]
  | [
      DJRoomTrack | DJExternalTrack,
      DJRoomTrack | DJExternalTrack,
      DJRoomTrack | DJExternalTrack,
      DJRoomTrack | DJExternalTrack,
      DJRoomTrack | DJExternalTrack
    ];
export type Kind = "roomTrack";
export type Trackid2 = string;
export type Title2 = string;
export type Artist2 = string;
export type Reason = string;
export type Kind1 = "external";
export type Title3 = string;
export type Artist3 = string;
export type Reason1 = string;
export type Coverurl = string | null;
export type Displayname2 = string;
export type Title4 = string;
export type Capacity = number;
export type Moderated = boolean;
export type Roomid = string;
export type Participantid = string;
export type Inviteurl = string;
export type Expiresat = number;
export type Id2 = string;
export type Title5 = string;
export type Status = "active" | "closed" | "expired";
export type Capacity1 = number;
export type Expiresat1 = number;
export type Hostparticipantid = string | null;
export type Moderated1 = boolean;
export type Id3 = string;
export type Displayname3 = string;
export type Role = "host" | "listener";
export type Connectionstate = "online" | "offline" | "connecting";
export type Trackid3 = string;
export type Mediaversion = string;
export type State = "loading" | "ready" | "buffering" | "autoplayBlocked" | "error";
export type Bufferedaheadms = number;
export type Autoplayallowed = boolean;
export type Canedit = boolean;
export type Participants = Participant[];
export type Roomid1 = string;
export type Epoch = string;
export type Trackid4 = string | null;
export type Mediaversion1 = string | null;
export type Status1 = "empty" | "paused" | "playing" | "ended";
export type Positionms = number;
export type Anchorservertimems = number;
export type Durationms1 = number;
export type Type = "play" | "pause" | "seek";
export type Nextstatus = "paused" | "playing" | "ended";
export type Positionms1 = number;
export type Effectiveatservertimems = number;
export type Trackid5 = string | null;
export type Mediaversion2 = string | null;
export type Presenceseq = number;
export type Playbackrevision = number;
export type Nexttrackid = string | null;
/**
 * @maxItems 20
 */
export type Suggestions1 =
  | []
  | [TrackSuggestion]
  | [TrackSuggestion, TrackSuggestion]
  | [TrackSuggestion, TrackSuggestion, TrackSuggestion]
  | [TrackSuggestion, TrackSuggestion, TrackSuggestion, TrackSuggestion]
  | [TrackSuggestion, TrackSuggestion, TrackSuggestion, TrackSuggestion, TrackSuggestion]
  | [TrackSuggestion, TrackSuggestion, TrackSuggestion, TrackSuggestion, TrackSuggestion, TrackSuggestion]
  | [
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion
    ]
  | [
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion
    ]
  | [
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion
    ]
  | [
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion
    ]
  | [
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion
    ]
  | [
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion
    ]
  | [
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion
    ]
  | [
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion
    ]
  | [
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion
    ]
  | [
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion
    ]
  | [
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion
    ]
  | [
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion
    ]
  | [
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion
    ]
  | [
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion,
      TrackSuggestion
    ];
export type Id4 = string;
export type Trackid6 = string;
export type Participantid1 = string;
export type Displayname4 = string;
/**
 * @maxItems 100
 */
export type Trackids = string[];
/**
 * @maxItems 100
 */
export type Skippedtrackids = string[];
export type Repeat = "off" | "all" | "one";
export type Shuffle = boolean;
export type Id5 = string;
export type Status2 = "singing" | "voting" | "finished";
export type Trackid7 = string;
/**
 * @minItems 2
 * @maxItems 4
 */
export type Singers =
  | [BattleSinger, BattleSinger]
  | [BattleSinger, BattleSinger, BattleSinger]
  | [BattleSinger, BattleSinger, BattleSinger, BattleSinger];
export type Participantid2 = string;
export type Displayname5 = string;
export type Singingscore = number;
export type Turnsscored = number;
export type Votes = number;
export type Total = number;
/**
 * @minItems 1
 * @maxItems 40
 */
export type Turns = [BattleTurn, ...BattleTurn[]];
export type Singerid = string;
export type Startms = number;
export type Endms = number;
export type Score = number | null;
export type Voterids = string[];
export type Winnerid = string | null;
export type Startedat = number;
export type Invitetoken = string;
export type Moderated2 = boolean;
export type Roomid2 = string;
export type Title6 = string;
export type Status3 = "active" | "closed" | "expired";
export type Participantcount = number;
export type Capacity2 = number;
export type Expiresat2 = number;
export type Invitetoken1 = string;
export type Displayname6 = string;
export type Participantid3 = string;
export type Role1 = "host" | "listener";
export type Expectedplaybackrevision = number;
export type Inviteurl1 = string;
export type Expiresat3 = number;
export type Filename = string;
export type Contenttype = "audio/mpeg" | "audio/wav" | "audio/x-wav" | "audio/mp4" | "audio/x-m4a";
export type Sizebytes = number;
export type Uploadid = string;
export type Uploadurl = string;
export type Expiresat4 = number;
export type Checksum = string | null;
export type Trackid8 = string;
export type Status4 = "processing";
export type Id6 = string;
export type Title7 = string;
export type Artist4 = string;
export type Durationms2 = number | null;
export type Status5 = "uploading" | "processing" | "ready" | "failed";
export type Errorcode = string | null;
export type Mediaversion3 = string | null;
export type Coverurl1 = string | null;
export type Lyricsurl = string | null;
export type Sourceuri = string | null;
export type Licenseid = string | null;
export type Licenseuri = string | null;
export type Kind2 = "synced" | "plain";
export type Source1 = "lrc" | "text" | "embedded" | "lrclib";
export type Lines = LyricLine[] | null;
export type T = number;
export type Text = string;
export type Text1 = string | null;
export type Text2 = string;
export type Id7 = string;
export type Participantid4 = string;
export type Displayname7 = string;
export type Text3 = string;
export type Createdat = number;
/**
 * @maxItems 100
 */
export type Items2 = ChatMessage[];
export type Stars = number;
export type Trackid9 = string;
export type Total1 = number;
export type Count = number;
export type Mine = number | null;
/**
 * @maxItems 500
 */
export type Items3 = RatingSummary[];
export type Items4 = Track[];
export type Nextcursor = string | null;
export type Url = string;
export type Expiresat5 = number;
export type Mediaversion4 = string;
export type Checksum1 = string;
export type Contenttype1 = string;
export type Code = string;
export type Message1 = string;
export type Requestid = string;
export type Details = ValidationDetail[] | ConflictDetail | null;
export type Field = string;
export type Code1 = string;
export type Capacity3 = number;
export type Moderated3 = boolean;
export type Canedit1 = boolean;
export type Expectedplaybackrevision1 = number;
export type Action = "next" | "previous" | "add" | "remove" | "move" | "options";
export type Trackid10 = string | null;
export type Toindex = number | null;
export type Repeat1 = ("off" | "all" | "one") | null;
export type Shuffle1 = boolean | null;
export type Status6 = "pending" | "approved" | "admitted" | "rejected" | "cancelled" | "expired" | "none";
export type Status7 = "pending" | "approved" | "admitted" | "rejected" | "cancelled" | "expired" | "none";
export type Id8 = string;
export type Displayname8 = string;
export type Requestedat = number;
export type Items5 = WaitingGuest[];
export type Admit = boolean;
export type Id9 = string;
export type Title8 = string;
export type Capacity4 = number;
export type Role2 = "host" | "listener";
export type Items6 = MyRoom[];
export type Action1 = "transfer" | "remove";
export type Query = string;
export type Source2 = "youtube" | "soundcloud";
export type Trackid11 = string;
export type Status8 = "uploading";
export type Title9 = string;
export type Artist5 = string;
export type Durationms3 = number | null;
export type Url1 = string;
export type Thumbnailurl = string | null;
export type Items7 = SongCandidate[];
export type Trackid12 = string;
export type Singerids = string[];
export type Turnindex = number;
export type Score1 = number;
export type Singerid1 = string;
export type Stage = "voting" | "finished";
export type Name = "invite_copied";
export type Channel = "copy" | "share" | "qr";
export type Name1 = "audio_unlocked";
export type Engine = "decoded" | "native";
export type Uafamily =
  | "telegram"
  | "vk"
  | "whatsapp"
  | "instagram"
  | "chrome"
  | "safari"
  | "firefox"
  | "edge"
  | "opera"
  | "yandex"
  | "samsung"
  | "other";
export type Name2 = "playback_started";
export type Trackid13 = string;
export type Revision = number;
export type Mssincecommand = number;
export type Name3 = "reconnect_result";
export type Ok = boolean;
export type Durationms4 = number;

export interface Bootstrap {
  csrfToken: Csrftoken;
  protocolVersion?: Protocolversion;
  limits: Limits;
}
export interface Limits {
  [k: string]: number;
}
export interface SignIn {
  email: Email;
  password: Password;
}
export interface SignUp {
  email: Email1;
  password: Password1;
  displayName: Displayname;
}
export interface AccountPassword {
  password: Password2;
}
export interface AuthState {
  user: AccountProfile | null;
}
export interface AccountProfile {
  id: Id;
  email: Email2;
  displayName: Displayname1;
  initials: Initials;
}
export interface AuthResult {
  user: AccountProfile;
  csrfToken: Csrftoken1;
}
export interface AccountHistory {
  items: Items;
}
export interface ListeningEntry {
  trackId: Trackid;
  title: Title;
  artist: Artist;
  playedAt: Playedat;
}
export interface LibraryList {
  items: Items1;
}
export interface LibraryTrack {
  id: Id1;
  title: Title1;
  artist: Artist1;
  durationMs: Durationms;
  addedAt: Addedat;
}
export interface AddLibraryTrack {
  trackId: Trackid1;
}
export interface DJRequest {
  message?: Message;
  source?: Source;
}
export interface DJResult {
  reply: Reply;
  suggestions: Suggestions;
}
export interface DJRoomTrack {
  kind: Kind;
  trackId: Trackid2;
  title: Title2;
  artist: Artist2;
  reason: Reason;
}
export interface DJExternalTrack {
  kind: Kind1;
  title: Title3;
  artist: Artist3;
  reason: Reason1;
  coverUrl?: Coverurl;
}
export interface CreateRoom {
  displayName: Displayname2;
  title?: Title4;
  capacity?: Capacity;
  moderated?: Moderated;
}
export interface CreateRoomResult {
  roomId: Roomid;
  participantId: Participantid;
  inviteUrl: Inviteurl;
  expiresAt: Expiresat;
  snapshot: Snapshot;
}
export interface Snapshot {
  room: Room;
  participants: Participants;
  playback: Playback;
  presenceSeq: Presenceseq;
  playbackRevision: Playbackrevision;
  playlist?: Playlist;
  battle?: Battle | null;
}
export interface Room {
  id: Id2;
  title: Title5;
  status: Status;
  capacity: Capacity1;
  expiresAt: Expiresat1;
  hostParticipantId: Hostparticipantid;
  moderated?: Moderated1;
}
export interface Participant {
  id: Id3;
  displayName: Displayname3;
  role: Role;
  connectionState: Connectionstate;
  readiness: Readiness | null;
  canEdit?: Canedit;
}
export interface Readiness {
  trackId: Trackid3;
  mediaVersion: Mediaversion;
  state: State;
  bufferedAheadMs: Bufferedaheadms;
  autoplayAllowed: Autoplayallowed;
}
export interface Playback {
  roomId: Roomid1;
  epoch: Epoch;
  trackId: Trackid4;
  mediaVersion: Mediaversion1;
  status: Status1;
  positionMs: Positionms;
  anchorServerTimeMs: Anchorservertimems;
  durationMs: Durationms1;
  pendingTransition: PendingTransition | null;
}
export interface PendingTransition {
  type: Type;
  nextStatus: Nextstatus;
  positionMs: Positionms1;
  effectiveAtServerTimeMs: Effectiveatservertimems;
  trackId?: Trackid5;
  mediaVersion?: Mediaversion2;
}
export interface Playlist {
  nextTrackId?: Nexttrackid;
  suggestions?: Suggestions1;
  trackIds?: Trackids;
  skippedTrackIds?: Skippedtrackids;
  repeat?: Repeat;
  shuffle?: Shuffle;
}
export interface TrackSuggestion {
  id: Id4;
  trackId: Trackid6;
  participantId: Participantid1;
  displayName: Displayname4;
}
/**
 * Karaoke battle: singers take turns on verses, the browser scores, the room votes.
 */
export interface Battle {
  id: Id5;
  status: Status2;
  trackId: Trackid7;
  singers: Singers;
  turns: Turns;
  voterIds?: Voterids;
  winnerId?: Winnerid;
  startedAt: Startedat;
}
export interface BattleSinger {
  participantId: Participantid2;
  displayName: Displayname5;
  singingScore?: Singingscore;
  turnsScored?: Turnsscored;
  votes?: Votes;
  total?: Total;
}
export interface BattleTurn {
  singerId: Singerid;
  startMs: Startms;
  endMs: Endms;
  score?: Score;
}
export interface PreviewInvite {
  inviteToken: Invitetoken;
}
export interface PreviewResult {
  moderated?: Moderated2;
  roomId: Roomid2;
  title: Title6;
  status: Status3;
  participantCount: Participantcount;
  capacity: Capacity2;
  expiresAt: Expiresat2;
}
export interface JoinRoom {
  inviteToken: Invitetoken1;
  displayName: Displayname6;
}
export interface JoinRoomResult {
  participantId: Participantid3;
  role: Role1;
  snapshot: Snapshot;
}
export interface CloseRoom {
  expectedPlaybackRevision: Expectedplaybackrevision;
}
export interface InviteResult {
  inviteUrl: Inviteurl1;
  expiresAt: Expiresat3;
}
export interface ReserveUpload {
  fileName: Filename;
  contentType: Contenttype;
  sizeBytes: Sizebytes;
}
export interface ReserveUploadResult {
  uploadId: Uploadid;
  uploadUrl: Uploadurl;
  requiredHeaders: Requiredheaders;
  expiresAt: Expiresat4;
}
export interface Requiredheaders {
  [k: string]: string;
}
export interface CompleteUpload {
  checksum?: Checksum;
}
export interface CompleteUploadResult {
  trackId: Trackid8;
  status?: Status4;
}
export interface Track {
  id: Id6;
  title: Title7;
  artist: Artist4;
  durationMs: Durationms2;
  status: Status5;
  errorCode?: Errorcode;
  mediaVersion?: Mediaversion3;
  coverUrl?: Coverurl1;
  lyricsUrl?: Lyricsurl;
  sourceUri?: Sourceuri;
  licenseId?: Licenseid;
  licenseUri?: Licenseuri;
}
export interface Lyrics {
  kind: Kind2;
  source: Source1;
  lines?: Lines;
  text?: Text1;
}
export interface LyricLine {
  t: T;
  text: Text;
}
export interface SendChat {
  text: Text2;
}
export interface ChatMessage {
  id: Id7;
  participantId: Participantid4;
  displayName: Displayname7;
  text: Text3;
  createdAt: Createdat;
}
export interface ChatHistory {
  items: Items2;
}
export interface SetRating {
  stars: Stars;
}
export interface RatingSummary {
  trackId: Trackid9;
  total: Total1;
  count: Count;
  mine?: Mine;
}
export interface RatingList {
  items: Items3;
}
export interface TrackList {
  items: Items4;
  nextCursor?: Nextcursor;
}
export interface PlaybackURL {
  url: Url;
  expiresAt: Expiresat5;
  mediaVersion: Mediaversion4;
  checksum: Checksum1;
  contentType: Contenttype1;
}
export interface HTTPError {
  error: ErrorBody;
}
export interface ErrorBody {
  code: Code;
  message: Message1;
  requestId: Requestid;
  details?: Details;
}
export interface ValidationDetail {
  field: Field;
  code: Code1;
}
export interface ConflictDetail {
  snapshot: Snapshot;
}
export interface RoomSettings {
  capacity: Capacity3;
  moderated: Moderated3;
}
export interface EditorPermission {
  canEdit: Canedit1;
}
export interface PlayerAction {
  expectedPlaybackRevision: Expectedplaybackrevision1;
  action: Action;
  trackId?: Trackid10;
  toIndex?: Toindex;
  repeat?: Repeat1;
  shuffle?: Shuffle1;
}
export interface AdmissionStatus {
  status: Status6;
}
export interface EntryResult {
  status: Status7;
  membership?: JoinRoomResult | null;
}
export interface WaitingList {
  items: Items5;
}
export interface WaitingGuest {
  id: Id8;
  displayName: Displayname8;
  requestedAt: Requestedat;
}
export interface AdmissionDecision {
  admit: Admit;
}
export interface MyRooms {
  items: Items6;
}
export interface MyRoom {
  id: Id9;
  title: Title8;
  capacity: Capacity4;
  role: Role2;
}
export interface MemberAction {
  action: Action1;
}
/**
 * A link to a song page or a free-text search query ("artist - title").
 */
export interface ImportTrack {
  query: Query;
  source?: Source2;
}
export interface ImportTrackResult {
  trackId: Trackid11;
  status?: Status8;
}
export interface SongSearchResult {
  items: Items7;
}
export interface SongCandidate {
  title: Title9;
  artist: Artist5;
  durationMs?: Durationms3;
  url: Url1;
  thumbnailUrl?: Thumbnailurl;
}
export interface StartBattle {
  trackId: Trackid12;
  singerIds: Singerids;
}
export interface BattleTurnScore {
  turnIndex: Turnindex;
  score: Score1;
}
export interface BattleVote {
  singerId: Singerid1;
}
export interface BattleStage {
  stage: Stage;
}
export interface InviteCopiedEvent {
  name: Name;
  props: InviteCopiedProps;
}
export interface InviteCopiedProps {
  channel: Channel;
}
export interface AudioUnlockedEvent {
  name: Name1;
  props: AudioUnlockedProps;
}
export interface AudioUnlockedProps {
  engine: Engine;
  uaFamily: Uafamily;
}
export interface PlaybackStartedEvent {
  name: Name2;
  props: PlaybackStartedProps;
}
export interface PlaybackStartedProps {
  trackId: Trackid13;
  revision: Revision;
  msSinceCommand: Mssincecommand;
}
export interface ReconnectResultEvent {
  name: Name3;
  props: ReconnectResultProps;
}
export interface ReconnectResultProps {
  ok: Ok;
  durationMs: Durationms4;
}
