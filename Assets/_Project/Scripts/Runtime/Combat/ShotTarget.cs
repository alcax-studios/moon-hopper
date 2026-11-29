using UnityEngine;

namespace Alcax.Combat
{
    /// <summary>Something that reacts to being shot or struck without health or a rigidbody (a TV screen, a panel).</summary>
    public interface IShotTarget
    {
        void OnShot(Vector3 point, Vector3 normal, Vector3 dir, float damage);
    }

    public static class ShotTargets
    {
        /// <summary>Tell whatever owns this collider that a round or a blow landed on it.</summary>
        public static void Notify(Collider c, Vector3 point, Vector3 normal, Vector3 dir, float damage)
        {
            if (c == null) return;
            var t = c.GetComponentInParent<IShotTarget>();
            t?.OnShot(point, normal, dir, damage);
        }
    }
}
