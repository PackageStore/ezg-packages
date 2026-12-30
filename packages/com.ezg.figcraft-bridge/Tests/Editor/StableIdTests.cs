using System.Collections.Generic;
using FigCraftBridge.Editor.Utils;
using NUnit.Framework;

namespace FigCraftBridge.Tests
{
    /// <summary>A prefab saved again gives its objects and placed components the ids of the save before.</summary>
    public class StableIdTests
    {
        private const string Guid = "0123456789abcdef0123456789abcdef";
        private const string Component = "abcdefabcdefabcdefabcdefabcdefab";

        [Test]
        public void PlacedComponentsAreMatchedByPlaceAndSiblingOrder()
        {
            var old = PrefabYaml.Parse(TwoInstances(101, 102));
            var saved = PrefabYaml.Parse(TwoInstances(201, 202));
            PrefabYaml NoFile(string guid) => null;

            var map = InstanceKeys.MatchInstances(InstanceKeys.Keys(old, NoFile), saved, NoFile);

            CollectionAssert.AreEquivalent(new Dictionary<long, long> { [201] = 101, [202] = 102 }, map);
        }

        [Test]
        public void NewObjectTakesTheIdItsPlaceHadBeforeTheImport()
        {
            var before = ObjectIdKeys.IdsByKey(PrefabDocs.Parse(OneChild(11, 12)));

            var rewritten = StableObjectIds.Rewrite(Guid, OneChild(91, 92), null, before);

            StringAssert.Contains("&11", rewritten);
            StringAssert.Contains("&12", rewritten);
            StringAssert.DoesNotContain("91", rewritten);
        }

        [Test]
        public void NewObjectWithoutHistoryGetsTheSameIdFromAnyRandomOne()
        {
            Assert.AreEqual(StableObjectIds.Rewrite(Guid, OneChild(91, 92), null, null),
                StableObjectIds.Rewrite(Guid, OneChild(71, 72), null, null));
        }

        [Test]
        public void AComponentAddedToAPlacedComponentKeepsItsId()
        {
            var rewritten = StableObjectIds.Rewrite(Guid, AddedGroup(91), AddedGroup(11), null);

            Assert.AreEqual(AddedGroup(11), rewritten);
        }

        [Test]
        public void ARewriteMayOnlyChangeIds()
        {
            Assert.IsTrue(PrefabDocs.SameButIds(OneChild(11, 12), OneChild(91, 92)));
            Assert.IsFalse(PrefabDocs.SameButIds(OneChild(11, 12), OneChild(91, 92).Replace("Child", "Other")));
        }

        private const string Root = "%YAML 1.1\n%TAG !u! tag:unity3d.com,2011:\n--- !u!1 &1\nGameObject:\n  m_Component:\n" +
                                    "  - component: {fileID: 2}\n  m_Name: Root\n--- !u!224 &2\nRectTransform:\n  m_GameObject: {fileID: 1}\n";

        private static string OneChild(long gameObject, long transform) =>
            Root + $"  m_Children:\n  - {{fileID: {transform}}}\n  m_Father: {{fileID: 0}}\n" +
            $"--- !u!1 &{gameObject}\nGameObject:\n  m_Component:\n  - component: {{fileID: {transform}}}\n  m_Name: Child\n" +
            $"--- !u!224 &{transform}\nRectTransform:\n  m_GameObject: {{fileID: {gameObject}}}\n  m_Children: []\n  m_Father: {{fileID: 2}}\n";

        /// <summary>Two instances of one component with the same name; <paramref name="first"/> is the first child.</summary>
        private static string TwoInstances(long first, long second) =>
            Root + $"  m_Children:\n  - {{fileID: {first}1}}\n  - {{fileID: {second}1}}\n  m_Father: {{fileID: 0}}\n" +
            Instance(second) + Instance(first);

        /// <summary>One instance with a CanvasGroup added to its root object.</summary>
        private static string AddedGroup(long group) =>
            Root + "  m_Children:\n  - {fileID: 1011}\n  m_Father: {fileID: 0}\n" + Instance(101) +
            "--- !u!1 &1012 stripped\nGameObject:\n  m_PrefabInstance: {fileID: 101}\n" +
            $"--- !u!225 &{group}\nCanvasGroup:\n  m_GameObject: {{fileID: 1012}}\n  m_Alpha: 0.5\n";

        private static string Instance(long id) =>
            $"--- !u!1001 &{id}\nPrefabInstance:\n  m_Modification:\n    m_TransformParent: {{fileID: 2}}\n    m_Modifications:\n" +
            $"    - target: {{fileID: 5, guid: {Component}, type: 3}}\n      propertyPath: m_Name\n      value: Cell\n" +
            $"  m_SourcePrefab: {{fileID: 100100000, guid: {Component}, type: 3}}\n" +
            $"--- !u!224 &{id}1 stripped\nRectTransform:\n  m_PrefabInstance: {{fileID: {id}}}\n";
    }
}
