using Alcax.Audio;
using Alcax.Core;
using Alcax.FX;
using UnityEngine;

namespace Alcax.Items
{
    /// <summary>
    /// A tap: E turns the water on (and you drink, if thirsty: water from the station's recyclers, free and endless);
    /// E again turns it off. With a TapWater at the spout the water visibly runs (stream, splash, sound); without one
    /// it's the old instant drink.
    /// </summary>
    public class Sink : Interactable
    {
        [SerializeField] float thirst = 25f;
        [SerializeField] TapWater tap;

        bool running;

        public override string Label => tap == null ? "DRINK" : running ? "TURN OFF TAP" : "TURN ON TAP";
        public override Vector3 FocusPoint => transform.position;

        void Awake() { if (reach < 2f) reach = 2f; }

        public override void Interact(GameObject who)
        {
            if (tap != null)
            {
                running = !running;
                tap.Running = running;
                SoundManager.PlayAt(Sfx.Pickup, transform.position, 0.25f, 0.2f);
                if (!running) return;
            }
            var v = who.GetComponent<Alcax.Player.PlayerVitals>();
            if (v == null) return;
            if (!v.Drink(thirst)) { if (tap == null) PlayerInventory.Instance?.Say("NOT THIRSTY"); return; }
            if (tap == null) SoundManager.PlayAt(Sfx.Pickup, transform.position, 0.35f, 0.15f);
        }
    }
}
