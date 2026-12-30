# Did we promote the right image?

An earlier script in a local delivery lab updated three familiar keys in an example block and reported success. The application’s image section was missing. What would you check before approving that change?

This exercise recreates the input that fooled the script. The replacement rejects it. A second fixture puts both blocks side by side so you can check which one changes.

## Try it locally

Use Python 3.10 or later in an isolated environment. Run one line at a time from this directory. Skip the first line if PyYAML 6.0.3 is already installed. Installation may use the network. The exercise itself runs offline.

**Expect the fourth command to exit with code 2.** That’s the missing-image test. Run the final command to check all 14 tests.

```sh
python -m pip install -r requirements.txt
python -B demo.py
python -B demo.py --rehearse
python -B demo.py --missing
python -B -m unittest -v
```

| Step | What to look for |
|---|---|
| Preview | Only the digest and tag change under **image**. The repository already matches. |
| Rehearsal | A temporary copy changes once. Repeating the request skips the write. Reapplying the prior image restores the original fixture byte for byte. |
| Missing image | The script reports a missing top-level image section even though **example** has all three keys. |

## What makes the change safe to review?

The [editor](promotion.py) finds one top-level **image** mapping in a single YAML document. It rejects missing fields, duplicate keys, aliases, anchors and explicit tags. The proposed image needs a synthetic workshop repository, a SHA-256 digest and a full commit tag.

Only the values of **repository**, **digest** and **tag** can change. The editor replaces those spans and reads the result again. Compare the [fixture](values.yaml) with the preview, then inspect the [tests](test_promotion.py) for the untouched example, database fields, comments and line endings.

## What remains unproven?

The lab uses small, trusted YAML fixtures and one writer. It checks the digest’s format. It never fetches the image or verifies its contents. A live rollback after a database migration would need a separate test.

This independent, AI-assisted exercise grew out of Bruno Ramos de Matos’s local delivery lab. The [Spring PetClinic project](https://github.com/spring-projects/spring-petclinic) provides the application context under Apache-2.0. This lab includes no upstream application code and deploys nothing.
