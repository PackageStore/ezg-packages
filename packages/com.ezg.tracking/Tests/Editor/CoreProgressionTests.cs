using System.Collections.Generic;
using NUnit.Framework;

namespace Ezg.Tracking.Tests
{
    public sealed class CoreProgressionTests : CoreTrackingFixture
    {
        private const long MINUTE = 60;

        private List<SentEvent> Runs => All(CoreEventNames.PROGRESSION);

        [Test]
        public void StartThenWin_SendsPlayIndexAndDuration()
        {
            CoreTracking.Initialize();
            CoreTracking.ProgressionStart("1-12", progression2: "hard", progression3: 3);
            Play(42.4);
            CoreTracking.ProgressionEnd(ProgressionResult.Win,
                new Dictionary<string, object> { ["custom_max_wave"] = 7L, ["status"] = "hacked" });

            Assert.AreEqual(2, Runs.Count);
            Assert.AreEqual("start", Runs[0]["status"]);
            Assert.AreEqual("main_gameplay", Runs[0]["category"]);
            Assert.AreEqual(1L, Runs[0]["play_index"]);
            Assert.AreEqual(3L, Runs[0]["progression3"]);
            Assert.IsNull(Runs[0]["duration"]);
            Assert.AreEqual("win", Runs[1]["status"]);
            Assert.AreEqual("hard", Runs[1]["progression2"]);
            Assert.AreEqual(42L, Runs[1]["duration"]);
            Assert.AreEqual(7L, Runs[1]["custom_max_wave"]);
        }

        [Test]
        public void PlayIndex_CountsPerCategoryAndProgression_AcrossLaunches()
        {
            CoreTracking.Initialize();
            CoreTracking.ProgressionStart("1");
            CoreTracking.ProgressionEnd(ProgressionResult.Lose);
            CoreTracking.ProgressionStart("1", "dungeon");
            CoreTracking.ProgressionEnd(ProgressionResult.Lose);

            Boot();
            CoreTracking.Initialize();
            CoreTracking.ProgressionStart("1");

            Assert.AreEqual(1L, Runs[2]["play_index"]);
            Assert.AreEqual(2L, Runs[4]["play_index"]);
        }

        [Test]
        public void ProgressionWithoutOptionalParams_LeavesThemOut()
        {
            CoreTracking.Initialize();
            CoreTracking.ProgressionStart("1");

            Assert.IsFalse(Runs[0].Parameters.ContainsKey("progression2"));
            Assert.IsFalse(Runs[0].Parameters.ContainsKey("progression3"));
        }

        [Test]
        public void EndWithoutStart_SendsNothing()
        {
            CoreTracking.Initialize();
            CoreTracking.ProgressionEnd(ProgressionResult.Win);

            Assert.IsEmpty(Sent);
        }

        [Test]
        public void StartWhileRunning_ClosesPreviousRunAsQuit()
        {
            CoreTracking.Initialize();
            CoreTracking.ProgressionStart("1");
            Play(5);
            CoreTracking.ProgressionStart("2");

            Assert.AreEqual("quit", Runs[1]["status"]);
            Assert.AreEqual(5L, Runs[1]["duration"]);
            Assert.AreEqual("2", Runs[2]["progression1"]);
        }

        [Test]
        public void ShortBackground_KeepsTheRun_AndIsNotCountedInDuration()
        {
            CoreTracking.Initialize();
            CoreTracking.ProgressionStart("1");
            Play(10);
            Background(29 * MINUTE);
            Play(5);
            CoreTracking.ProgressionEnd(ProgressionResult.Win);

            Assert.AreEqual(2, Runs.Count);
            Assert.AreEqual(15L, Runs[1]["duration"]);
        }

        [Test]
        public void LongBackground_SendsQuitOnce_AndPlayingOnOpensANewRun()
        {
            CoreTracking.Initialize();
            CoreTracking.ProgressionStart("1");
            Play(10);
            Background(31 * MINUTE);

            Assert.AreEqual("quit", Runs[1]["status"]);
            Assert.AreEqual(10L, Runs[1]["duration"]);

            Play(7);
            CoreTracking.ProgressionEnd(ProgressionResult.Win);

            Assert.AreEqual(4, Runs.Count);
            Assert.AreEqual("start", Runs[2]["status"]);
            Assert.AreEqual(2L, Runs[2]["play_index"]);
            Assert.AreEqual("win", Runs[3]["status"]);
            Assert.AreEqual(7L, Runs[3]["duration"]);
        }

        [Test]
        public void AppKilledMidRun_SendsQuitOnNextLaunch_Once()
        {
            CoreTracking.Initialize();
            CoreTracking.ProgressionStart("3");
            Play(20);
            CoreTracking.OnAppPaused();

            Boot();
            Utc += 60;
            CoreTracking.Initialize();

            Assert.AreEqual(2, Runs.Count);
            Assert.AreEqual("quit", Runs[1]["status"]);
            Assert.AreEqual("3", Runs[1]["progression1"]);
            Assert.AreEqual(20L, Runs[1]["duration"]);

            Boot();
            CoreTracking.Initialize();
            Assert.AreEqual(2, Runs.Count);
        }

        [Test]
        public void ResumableGame_BackWithin30Minutes_ContinuesTheSameRun()
        {
            CoreTracking.Initialize(true);
            CoreTracking.ProgressionStart("3");
            Play(20);
            CoreTracking.OnAppPaused();

            Boot();
            Utc += 10 * MINUTE;
            Now = 1;
            CoreTracking.Initialize(true);
            Assert.IsTrue(CoreTracking.ProgressionResume());
            Play(5);
            CoreTracking.ProgressionEnd(ProgressionResult.Lose);

            Assert.AreEqual(2, Runs.Count);
            Assert.AreEqual("lose", Runs[1]["status"]);
            Assert.AreEqual(25L, Runs[1]["duration"]);
        }

        [Test]
        public void ResumableGame_BackAfter30Minutes_QuitsAndStartsANewRun()
        {
            CoreTracking.Initialize(true);
            CoreTracking.ProgressionStart("3");
            CoreTracking.OnAppPaused();

            Boot();
            Utc += 31 * MINUTE;
            CoreTracking.Initialize(true);
            Assert.AreEqual("quit", Runs[1]["status"]);

            Assert.IsTrue(CoreTracking.ProgressionResume());
            Assert.AreEqual("start", Runs[2]["status"]);
            Assert.AreEqual(2L, Runs[2]["play_index"]);
        }

        [Test]
        public void CurrentProgression_IsTheHighestMainProgression()
        {
            CoreTracking.Initialize();
            CoreTracking.ProgressionStart("1-12");
            CoreTracking.ProgressionStart("1-2");
            CoreTracking.ProgressionStart("9-9", "dungeon");
            Assert.AreEqual("1-12", CoreTracking.CurrentProgression);

            CoreTracking.ProgressionStart("2-1");
            Boot();
            Assert.AreEqual("2-1", CoreTracking.CurrentProgression);
        }

        [TestCase("10", "9", 1)]
        [TestCase("1-2", "1-12", -1)]
        [TestCase("1-2", "1-2", 0)]
        [TestCase("Forest", "Desert", 1)]
        [TestCase("1", "", 1)]
        public void CompareProgression(string next, string current, int expected)
        {
            Assert.AreEqual(expected, System.Math.Sign(CoreTracking.CompareProgression(next, current)));
        }
    }
}
