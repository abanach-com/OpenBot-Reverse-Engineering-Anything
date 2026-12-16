/* Original Notes caller for https://github.com/nightly-labs/openbot. */
#include <stdio.h>

int notes_lookup(int id);

int main(void)
{
    printf("%d\n", notes_lookup(7));
    return 0;
}
