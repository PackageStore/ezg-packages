using System.Linq;
using NUnit.Framework;

namespace Ezg.Tracking.Tests
{
    public sealed class CoreResourceTests : CoreTrackingFixture
    {
        [Test]
        public void QuickRepeats_MergeIntoOneEvent()
        {
            CoreTracking.Initialize();
            CoreTracking.ResourceSpend("gold", 10, 90, "upgrade", "hero");
            Play(1);
            CoreTracking.ResourceSpend("gold", 10, 80, "upgrade", "hero");
            Play(1);
            Assert.IsEmpty(Sent);

            Play(1);
            var spend = Single(CoreEventNames.RESOURCE_SPEND);
            Assert.AreEqual(20d, spend["value"]);
            Assert.AreEqual(80d, spend["remain_value"]);
            Assert.AreEqual("hero", spend["source_id"]);
        }

        [Test]
        public void DifferentSourceItemOrEvent_AreNotMerged()
        {
            CoreTracking.Initialize();
            CoreTracking.ResourceEarn("gold", 1, 1, "shop");
            CoreTracking.ResourceEarn("gold", 1, 2, "shop", "gold_pack_1");
            CoreTracking.ResourceEarn("gem", 1, 1, "shop");
            CoreTracking.ResourceBuy("gold", 1, 3, "shop");
            CoreTracking.ResourceEarn("gold", 1, 4, "mission");
            Play(2);

            Assert.AreEqual(5, Sent.Count);
        }

        [Test]
        public void InvalidRows_AreDropped()
        {
            CoreTracking.Initialize();
            CoreTracking.ResourceEarn("", 1, 1, "shop");
            CoreTracking.ResourceEarn("gold", 0, 1, "shop");
            CoreTracking.ResourceEarn("gold", -5, 1, "shop");
            Play(2);

            Assert.IsEmpty(Sent);
        }

        [Test]
        public void NamesAreSnakeCase_SourceIdIsKeptAsIs()
        {
            CoreTracking.Initialize();
            CoreTracking.ResourceEarn("Gun Shard 3", 1, 1, "DailyReward", "GIFT2026", CoreEventValues.ITEM_ITEM);
            Play(2);

            var earn = Single(CoreEventNames.RESOURCE_EARN);
            Assert.AreEqual("gun_shard_3", earn["item_name"]);
            Assert.AreEqual("daily_reward", earn["source_type"]);
            Assert.AreEqual("GIFT2026", earn["source_id"]);
        }

        [Test]
        public void AppGoesToBackground_FlushesPendingAndSessionTotals()
        {
            CoreTracking.Initialize();
            CoreTracking.ResourceEarn("energy", 1, 1, "auto_restore", untilSessionEnd: true);
            Play(60);
            CoreTracking.ResourceEarn("energy", 1, 2, "auto_restore", untilSessionEnd: true);
            Play(60);
            CoreTracking.ResourceEarn("gold", 5, 5, "shop");
            Assert.IsEmpty(Sent);

            CoreTracking.OnAppPaused();
            var earns = All(CoreEventNames.RESOURCE_EARN);
            Assert.AreEqual(2, earns.Count);
            Assert.AreEqual(2d, earns.Single(e => (string)e["item_name"] == "energy")["value"]);
        }

        [Test]
        public void ResourcesOfTheRun_AreSentBeforeItsEndEvent()
        {
            CoreTracking.Initialize();
            CoreTracking.ProgressionStart("1");
            CoreTracking.ResourceSpend("gold", 1, 1, "revive");
            CoreTracking.ProgressionEnd(ProgressionResult.Lose);

            Assert.AreEqual(CoreEventNames.RESOURCE_SPEND, Sent[1].Name);
            Assert.AreEqual(CoreEventNames.PROGRESSION, Sent[2].Name);
        }
    }
}
