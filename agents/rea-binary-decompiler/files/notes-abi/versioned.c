/* Original Notes symbol-version fixture for https://github.com/nightly-labs/openbot. */
#ifndef NEW_ONLY
int notes_old(int id) { return id + 10; }
#ifdef OLD_ONLY
__asm__(".symver notes_old,notes_lookup@@NOTES_1.0,remove");
#else
__asm__(".symver notes_old,notes_lookup@NOTES_1.0,remove");
#endif
#endif

#ifndef OLD_ONLY
int notes_new(int id) { return id + 20; }
__asm__(".symver notes_new,notes_lookup@@NOTES_2.0,remove");
#endif

/* Keep both version nodes in use in every library, independently of notes_lookup. */
int notes_catalog_version(void) { return 1; }
int notes_index_version(void) { return 2; }
