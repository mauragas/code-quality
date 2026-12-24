namespace ConsumerProof;

/// <summary>Greets people by name.</summary>
/// <param name="name">The name to greet.</param>
public sealed class Greeter(string name)
{
    /// <summary>Returns a greeting for the configured name.</summary>
    /// <returns>The greeting text.</returns>
    public string Greet()
    {
        return "Hello, " + name;
    }
}
