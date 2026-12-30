using System.Linq;
using Ezg.Tracking.UI;
using NUnit.Framework;
using UnityEngine;
using UnityEngine.UI;

namespace Ezg.Tracking.Tests
{
    public sealed class CoreEventsTests : CoreTrackingFixture
    {
        [Test]
        public void EveryCoreEvent_MatchesTheSchema()
        {
            CoreTracking.Initialize();
            CoreTracking.TutorialStart("OpenShop", 1);
            CoreTracking.TutorialEnd("OpenShop", 1);
            CoreTracking.ProgressionStart("1");
            CoreTracking.ProgressionEnd(ProgressionResult.Complete);
            CoreTracking.ResourceEarn("gold", 1, 1, "shop");
            CoreTracking.ResourceBuy("gold", 1, 1, "shop");
            CoreTracking.ResourceSpend("gold", 1, 1, "shop");
            CoreTracking.FeatureUnlock("DailyLogin");
            CoreTracking.ButtonClick("shop", "btn_close");
            CoreTracking.AdImpression("Max", "Mintegral", CoreEventValues.AD_BANNER, "unit", 0.01, "home");
            CoreTracking.IapPurchaseSuccess("com.x.gem", 1.99, "USD");
            CoreTracking.IapPurchaseFailed("com.x.gem", "UserCancelled");
            Play(2);

            // Fixture đã soát từng event theo schema; ở đây chỉ cần chắc không sót event nào của sheet.
            CollectionAssert.AreEquivalent(SchemaEventNames(), Sent.Select(e => e.Name).Distinct());
        }

        [Test]
        public void EventsBeforeFirebase_AreQueuedAndSentInOrder()
        {
            SinkReady = false;
            CoreTracking.ButtonClick("splash", "a");
            CoreTracking.Initialize();
            CoreTracking.ButtonClick("splash", "b");
            CoreTracking.Tick();
            Assert.IsEmpty(Sent);

            SinkReady = true;
            CoreTracking.Tick();
            CollectionAssert.AreEqual(new[] { "a", "b" }, Sent.Select(e => e["button_name"]));
        }

        [Test]
        public void NothingIsSent_UntilInitialize()
        {
            CoreTracking.ButtonClick("home", "play");
            CoreTracking.Tick();
            Assert.IsEmpty(Sent);

            CoreTracking.Initialize();
            Assert.AreEqual(1, Sent.Count);
        }

        [Test]
        public void Queue_IsBounded()
        {
            for (var i = 0; i < CoreTracking.QUEUE_MAX + 10; i++) CoreTracking.ButtonClick("home", "b" + i);
            Assert.AreEqual(CoreTracking.QUEUE_MAX, CoreTracking.QueuedCount);
        }

        [Test]
        public void IsTrackingFalse_SendsNothing_ButStillLogs()
        {
            CoreTracking.Initialize();
            TrackingService.IsTracking = false;
            CoreTracking.ButtonClick("home", "play");

            Assert.IsEmpty(Sent);
            StringAssert.Contains("button_name=play", CoreTracking.Log.Last());
        }

        [Test]
        public void SenderThrowing_NeverReachesTheGame()
        {
            CoreTracking.Initialize();
            CoreTracking.Sender = (_, __) => throw new System.InvalidOperationException("sdk");
            Assert.DoesNotThrow(() => CoreTracking.ButtonClick("home", "play"));
        }

        [Test]
        public void IapFailure_CarriesReason_AndNullTextErrorCode()
        {
            CoreTracking.Initialize();
            CoreTracking.IapPurchaseFailed("com.x.gem", "UserCancelled", triggerType: CoreEventValues.IAP_TRIGGER_POPUP);

            var purchase = Single(CoreEventNames.IAP_PURCHASE);
            Assert.AreEqual(0L, purchase["purchase_status"]);
            Assert.AreEqual("UserCancelled", purchase["fail_reason"]);
            Assert.AreEqual("null", purchase["error_code"]);
            Assert.AreEqual("popup", purchase["trigger_type"]);
        }

        [Test]
        public void AdRevenueUnknown_IsSentAsZero()
        {
            CoreTracking.Initialize();
            CoreTracking.AdImpression("Max", "Unity", CoreEventValues.AD_REWARDED, "unit", -1, "shop");
            Assert.AreEqual(0d, Single(CoreEventNames.AD_IMPRESSION)["value"]);
        }

        [TestCase("RemoveAdsPack", "remove_ads_pack")]
        [TestCase("IAPShop", "iap_shop")]
        [TestCase("Button (1)", "button_1")]
        [TestCase("btn_close(Clone)", "btn_close")]
        [TestCase("gem_pack_1", "gem_pack_1")]
        [TestCase("Nút Mua", "n_t_mua")]
        [TestCase("", "")]
        public void ToSnake(string input, string expected)
        {
            Assert.AreEqual(expected, TrackingText.ToSnake(input));
        }

        [Test]
        public void ButtonTracker_SkipsDisabledButtons()
        {
            CoreTracking.Initialize();
            var go = new GameObject("BtnPlay", typeof(RectTransform), typeof(Image), typeof(Button));
            try
            {
                ButtonClickTracker.Track(go);
                Assert.AreEqual("btn_play", Single(CoreEventNames.BUTTON_CLICK)["button_name"]);

                go.GetComponent<Button>().interactable = false;
                ButtonClickTracker.Track(go);
                Assert.AreEqual(1, Sent.Count);
            }
            finally
            {
                Object.DestroyImmediate(go);
            }
        }
    }
}
