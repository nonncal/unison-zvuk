import type { Bootstrap, SignIn, SignUp, AccountPassword, AuthState, AuthResult, AccountHistory, DJRequest, DJResult, CreateRoom, CreateRoomResult, PreviewInvite, PreviewResult, JoinRoom, JoinRoomResult, CloseRoom, Snapshot, InviteResult, ReserveUpload, ReserveUploadResult, CompleteUpload, CompleteUploadResult, Track, Lyrics, TrackList, PlaybackURL, HTTPError, RoomSettings, EditorPermission, PlayerAction, AdmissionStatus, EntryResult, WaitingList, AdmissionDecision, MyRooms, MemberAction, ImportTrack, ImportTrackResult, SongSearchResult, Battle, StartBattle, BattleTurnScore, BattleVote, BattleStage } from './http-v1'

export interface HTTPModels {
  Bootstrap: Bootstrap
  SignIn: SignIn
  SignUp: SignUp
  AccountPassword: AccountPassword
  AuthState: AuthState
  AuthResult: AuthResult
  AccountHistory: AccountHistory
  DJRequest: DJRequest
  DJResult: DJResult
  CreateRoom: CreateRoom
  CreateRoomResult: CreateRoomResult
  PreviewInvite: PreviewInvite
  PreviewResult: PreviewResult
  JoinRoom: JoinRoom
  JoinRoomResult: JoinRoomResult
  CloseRoom: CloseRoom
  Snapshot: Snapshot
  InviteResult: InviteResult
  ReserveUpload: ReserveUpload
  ReserveUploadResult: ReserveUploadResult
  CompleteUpload: CompleteUpload
  CompleteUploadResult: CompleteUploadResult
  Track: Track
  Lyrics: Lyrics
  TrackList: TrackList
  PlaybackURL: PlaybackURL
  HTTPError: HTTPError
  RoomSettings: RoomSettings
  EditorPermission: EditorPermission
  PlayerAction: PlayerAction
  AdmissionStatus: AdmissionStatus
  EntryResult: EntryResult
  WaitingList: WaitingList
  AdmissionDecision: AdmissionDecision
  MyRooms: MyRooms
  MemberAction: MemberAction
  ImportTrack: ImportTrack
  ImportTrackResult: ImportTrackResult
  SongSearchResult: SongSearchResult
  Battle: Battle
  StartBattle: StartBattle
  BattleTurnScore: BattleTurnScore
  BattleVote: BattleVote
  BattleStage: BattleStage
}
