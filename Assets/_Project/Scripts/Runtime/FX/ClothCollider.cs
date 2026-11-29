using UnityEngine;

namespace Alcax.FX
{
    /// <summary>
    /// Marks a trigger collider (capsule, sphere, or box) as a shape cloth drapes around, without it stopping
    /// bullets, the player, or anything else: a plant's leafy canopy, a lamp shade. Solid colliders near the cloth
    /// count anyway; this is for volumes that are soft or sparse in real life.
    /// </summary>
    [RequireComponent(typeof(Collider))]
    public class ClothCollider : MonoBehaviour
    {
        void Reset() => GetComponent<Collider>().isTrigger = true;
    }
}
