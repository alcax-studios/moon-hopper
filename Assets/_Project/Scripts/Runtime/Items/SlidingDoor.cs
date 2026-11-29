using Alcax.Audio;
using Alcax.Core;
using UnityEngine;

namespace Alcax.Items
{
    /// <summary>
    /// A sliding glass door (the balcony): E opens or closes it, the leaf gliding along its track. It stays where you
    /// leave it. Openness (0 shut, 1 open) is read by whatever the opening lets through (the air that moves the
    /// curtains).
    /// </summary>
    public class SlidingDoor : Interactable
    {
        [SerializeField] string thing = "Balcony door";
        [Tooltip("The moving leaf (its collider moves with it).")]
        [SerializeField] Transform leaf;
        [Tooltip("Where the leaf goes when open, relative to where it sits shut (local to the door).")]
        [SerializeField] Vector3 openOffset = new Vector3(2.4f, 0f, 0f);
        [SerializeField] float seconds = 1.1f;

        bool open;
        float t;
        Vector3 shutPos;

        public bool IsOpen => open;
        public float Openness => t * t * (3f - 2f * t);
        public override string Label => (open ? "CLOSE " : "OPEN ") + thing.ToUpperInvariant();
        public override Vector3 FocusPoint => leaf != null ? leaf.position + Vector3.up * 1.1f : transform.position;

        void Awake() { if (leaf != null) shutPos = leaf.localPosition; }

        public override void Interact(GameObject who)
        {
            open = !open;
            SoundManager.PlayAt(open ? Sfx.DoorOpen : Sfx.DoorClose, FocusPoint, 0.4f, 0.1f);
        }

        void Update()
        {
            if (leaf == null) return;
            float target = open ? 1f : 0f;
            if (Mathf.Approximately(t, target)) return;
            t = Mathf.MoveTowards(t, target, Time.deltaTime / Mathf.Max(0.05f, seconds));
            leaf.localPosition = shutPos + openOffset * Openness;
        }
    }
}
