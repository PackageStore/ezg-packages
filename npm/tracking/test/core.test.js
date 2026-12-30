import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, existsSync } from 'node:fs';
import { fixture, schema } from './helpers.js';
import { compareProgression } from '../src/core.js';
import { toSnake } from '../src/text.js';
import { uaProperties } from '../src/properties.js';

const check = f => assert.deepEqual(f.errors, []);

test('schema giống hệt bản của package Unity', () => {
  const unity = new URL('../../../packages/com.ezg.tracking/Schema/core-events.json', import.meta.url);
  if (existsSync(unity)) assert.deepEqual(schema, JSON.parse(readFileSync(unity, 'utf8')));
  assert.equal(schema.events.length, 9);
});

test('đủ 9 event CORE, đúng schema', () => {
  const f = fixture(), t = f.core;
  t.tutorialStart('First Battle', 1); t.tutorialEnd('First Battle', 1);
  t.progressionStart('1-1'); t.progressionEnd('win', { custom_wave: 3 });
  t.resourceEarn({ item: 'gold', value: 10, remain: 10, source: 'mission' });
  t.resourceBuy({ item: 'gem', value: 80, remain: 80, source: 'shop', sourceId: 'gem_pack_1' });
  t.resourceSpend({ item: 'gold', value: 5, remain: 5, source: 'upgrade' });
  t.featureUnlock('Shop'); t.buttonClick('shop', 'BuyButton');
  t.adImpression({ platform: 'Max', network: 'AdMob', format: 'video_rewarded', unitId: 'u', value: 0.01, placement: 'shop' });
  t.iapPurchaseSuccess({ productId: 'p', price: 1.99, currency: 'USD', trigger: 'popup' });
  t.iapPurchaseFailed({ productId: 'p', reason: 'UserCancelled' });
  check(f);
  assert.deepEqual([...new Set(f.sent.map(e => e.name))].sort(), schema.events.map(e => e.name).sort());
});

test('play_index tăng theo màn, duration không tính lúc nằm nền', () => {
  const f = fixture();
  f.core.progressionStart(3); f.pass(10000);
  f.core.pause(); f.pass(60000); f.core.resume(); f.pass(5000);
  f.core.progressionEnd('lose');
  f.core.progressionStart(3);
  const [start, end, again] = f.take();
  assert.deepEqual([start.status, start.play_index, start.progression1], ['start', 1, '3']);
  assert.deepEqual([end.status, end.duration], ['lose', 15]);
  assert.equal(again.play_index, 2);
  check(f);
});

test('thoát app giữa màn: quit gửi ở lần mở sau', () => {
  const f = fixture();
  f.core.progressionStart('1-2'); f.pass(8000); f.core.pause(); f.take();
  f.pass(5000); f.open();
  const [quit] = f.take();
  assert.deepEqual([quit.status, quit.progression1, quit.duration, quit.play_index], ['quit', '1-2', 8, 1]);
  f.open();
  assert.equal(f.take().length, 0);
  check(f);
});

test('game chơi tiếp được màn dở: dưới 30 phút không gửi gì, quá 30 phút là quit + lượt mới', () => {
  const f = fixture();
  f.core.progressionStart('5'); f.pass(4000); f.core.pause(); f.take();
  f.pass(60000); f.open({ resumesRun: true });
  assert.equal(f.core.progressionResume(), true);
  f.pass(6000); f.core.progressionEnd('win');
  assert.deepEqual(f.take().map(e => [e.status, e.duration]), [['win', 10]]);

  f.core.progressionStart('6'); f.pass(1000); f.core.pause(); f.take();
  f.pass(31 * 60000); f.open({ resumesRun: true });
  f.core.progressionResume(); f.pass(2000); f.core.progressionEnd('win');
  assert.deepEqual(f.take().map(e => [e.status, e.play_index]), [['quit', 1], ['start', 2], ['win', 2]]);
  check(f);
});

test('nằm nền quá 30 phút rồi chơi nốt: quit, rồi start + end mới', () => {
  const f = fixture();
  f.core.progressionStart('7'); f.pass(3000); f.core.pause(); f.pass(31 * 60000); f.core.resume(); f.pass(2000);
  f.core.progressionEnd('win');
  assert.deepEqual(f.take().map(e => [e.status, e.duration]), [['start', undefined], ['quit', 3], ['start', undefined], ['win', 2]]);
  check(f);
});

test('tài nguyên liền tay cùng nguồn gộp một event; khác nguồn thì không', () => {
  const f = fixture();
  f.core.resourceEarn({ item: 'gold', value: 5, remain: 5, source: 'mission' }); f.pass(1000);
  f.core.resourceEarn({ item: 'gold', value: 7, remain: 12, source: 'mission' });
  f.core.resourceEarn({ item: 'gold', value: 1, remain: 13, source: 'shop_ads' });
  f.pass(1000); f.core.tick(); assert.equal(f.take().length, 0);
  f.pass(600); f.core.tick();
  assert.deepEqual(f.take().map(e => [e.source_type, e.value, e.remain_value]), [['mission', 12, 12], ['shop_ads', 1, 13]]);
  f.core.resourceEarn({ item: 'energy', value: 1, remain: 1, source: 'auto_restore', untilSessionEnd: true });
  f.pass(60000); f.core.tick(); assert.equal(f.take().length, 0);
  f.core.pause(); assert.equal(f.take().length, 1);
  f.core.resourceSpend({ item: 'gold', value: 0, remain: 1, source: 'shop' }); f.core.pause();
  assert.equal(f.take().length, 0);
  check(f);
});

test('event tới sớm được giữ và gửi đúng thứ tự; tắt thì không gửi', () => {
  const f = fixture();
  f.ready = false;
  f.core.featureUnlock('a'); f.core.featureUnlock('b');
  assert.equal(f.take().length, 0);
  f.ready = true; f.core.tick();
  assert.deepEqual(f.take().map(e => e.feature_name), ['a', 'b']);
  f.core.enabled = false; f.core.featureUnlock('c');
  assert.equal(f.take().length, 0);
});

test('chuỗi và so tiến trình giống Unity', () => {
  assert.deepEqual(['RemoveAdsPack', 'Button (1)', 'gem_pack_1', 'IAPShop', '__a__'].map(toSnake),
    ['remove_ads_pack', 'button_1', 'gem_pack_1', 'iap_shop', 'a']);
  assert.ok(compareProgression('1-12', '1-2') > 0 && compareProgression('9', '10') < 0 && compareProgression('boss', '3') > 0);
});

test('ua_*: chưa có, organic, quảng cáo', () => {
  assert.equal(uaProperties(null).ua_network, 'Unattributed');
  assert.deepEqual(uaProperties({ media_source: 'Organic' }), { ua_network: 'Organic', ua_campaign: 'Organic', ua_adgroup: 'Organic', ua_creative: 'Organic' });
  assert.deepEqual(uaProperties({ media_source: 'x_int', campaign: 'c', adset_id: '7' }),
    { ua_network: 'x_int', ua_campaign: 'c', ua_adgroup: '7', ua_creative: 'Unavailable' });
});
