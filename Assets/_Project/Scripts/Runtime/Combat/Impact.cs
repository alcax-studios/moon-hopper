using UnityEngine;

namespace Alcax.Combat
{
    /// <summary>
    /// What a hit does to loose things: each weapon gives an impulse (WeaponData.impactForce, N·s per round, pellet,
    /// bolt, or swing) at the point of impact. Heavy things slide or tip; light things fly, but no faster than
    /// MaxKick so a mug isn't launched across the station. Cloth (curtains) takes the same impulse at the vertices
    /// the shot passes through.
    /// </summary>
    public static class Impact
    {
        /// <summary>Highest speed change one hit gives anything (m/s).</summary>
        public const float MaxKick = 4.5f;

        /// <summary>A shot or swing's path from origin along dir for length metres (to where it stopped), with its impulse.</summary>
        public static event System.Action<Vector3, Vector3, float, float> Passed;

        public static void Push(Rigidbody rb, Vector3 dir, Vector3 point, float impulse)
        {
            if (rb == null || rb.isKinematic || impulse <= 0f) return;
            // Breakable things take the full blow first (a mug shot by a pistol shatters rather than flying off)
            if (rb.TryGetComponent<Breakable>(out var brk)) { brk.Hit(impulse, point, dir); if (brk.Gone) return; }
            impulse = Mathf.Min(impulse, rb.mass * MaxKick);
            rb.AddForceAtPosition(dir.normalized * impulse, point, ForceMode.Impulse);
        }

        /// <summary>Tell cloth and other non-rigid receivers a shot went through here.</summary>
        public static void Along(Vector3 origin, Vector3 dir, float length, float impulse)
        {
            if (impulse > 0f && length > 0f) Passed?.Invoke(origin, dir.normalized, length, impulse);
        }

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)]
        static void ResetStatics() => Passed = null;
    }
}
