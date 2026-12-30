export type ProgressionResult = 'win' | 'lose' | 'complete' | 'quit';
export type FeatureCategory = 'feature' | 'monetization' | 'event' | 'zone' | 'store';
export type AdFormat = 'native' | 'banner' | 'interstitial' | 'video_rewarded';
export type IapTrigger = 'popup' | 'click';

export interface ResourceOptions {
  /** Tên cố định, không localize: gold, gem, pet_3. */
  item: string;
  /** Số lượng nhận / tiêu, luôn dương. */
  value: number;
  /** Số dư SAU khi nhận / tiêu. */
  remain: number;
  /** source_type theo tab Rule; nhận nhờ xem video thì thêm đuôi _ads. */
  source: string;
  sourceId?: string | number;
  itemType?: 'currency' | 'item';
  /** Tài nguyên tự tăng liên tục (idle, hồi năng lượng): cộng dồn, gửi khi app vào nền. */
  untilSessionEnd?: boolean;
}

export interface IapInfo { productId: string; price?: number; currency?: string; trigger?: IapTrigger; }

export interface AdInfo {
  platform: string; network?: string; format: AdFormat; unitId?: string;
  /** Doanh thu; số âm (SDK không có số liệu) được gửi thành 0. */
  value?: number; currency?: string; placement?: string;
}

export interface UserInfo { playerId?: string; progression?: string | number; currencies?: Record<string, number>; }

export interface EzgTrackingApi {
  readonly platform: 'android' | 'ios' | 'web';
  readonly playerId: string;
  readonly currentProgression: string;
  readonly userProperties: Record<string, string>;
  /** Kết quả từng bước khởi động SDK. */
  readonly boot: { label: string; state: string }[];
  readonly log: { t: number; name: string; params: Record<string, unknown> }[];
  /** false = ngừng gửi (vẫn ghi log). */
  enabled: boolean;
  userInfo: (() => UserInfo) | null;

  progressionStart(progression1: string | number, options?: { category?: string; progression2?: string; progression3?: number }): void;
  progressionEnd(result: ProgressionResult, customParams?: Record<string, string | number>): void;
  progressionResume(): boolean;
  tutorialStart(name: string, index: number): void;
  tutorialEnd(name: string, index: number): void;
  resourceEarn(options: ResourceOptions): void;
  resourceBuy(options: ResourceOptions): void;
  resourceSpend(options: ResourceOptions): void;
  featureUnlock(name: string, category?: FeatureCategory): void;
  buttonClick(screen: string, button: string): void;

  setAdPlacement(placement: string): void;
  adImpression(info: AdInfo): void;
  setIapTrigger(productId: string, trigger: IapTrigger): void;
  trackPurchase<T>(run: () => Promise<T>, info: IapInfo): Promise<T>;
  iapPurchaseSuccess(info: IapInfo): void;
  iapPurchaseFailed(info: IapInfo & { reason?: string; errorCode?: string | null }): void;

  /** Event ngoài bộ CORE, đã được Data duyệt. */
  send(name: string, params?: Record<string, string | number>): void;
  appsFlyerEvent(name: string, values?: Record<string, unknown>): void;
  addSink(sink: (name: string, params: Record<string, unknown>) => void): void;
  start(options?: { resumesRun?: boolean }): void;
}

declare const EzgTracking: EzgTrackingApi;
export default EzgTracking;
declare global { interface Window { EzgTracking: EzgTrackingApi; EZG_TRACKING?: Record<string, unknown>; } }
