# Versions of one screen

The user picks by using them, so they are real versions in the running app, not pictures.

1. **Count and difference.** 2 to 5 versions; about three when the user names no number. They differ
   in structure (layout, order, what leads), not in colour or radius. Name each in a few words.
2. **Where they live.** In the screen's own route, on real data and the repo's components and tokens.
   Each version is its own component; a small switcher renders one of them.
3. **The switcher.** Number keys 1 to 5 switch, and a corner label shows the number and name. Keys
   typed into a field are ignored. The choice is kept in the URL, so a reload stays on it.
4. **Check them.** Start the app and open every version before saying it is ready. Give the user the
   address and the list.
5. **Nothing is committed** while the switcher exists. Mark every file and line added for the
   choice with the comment `EPF3-VARIANT`.
6. **After the pick.** Move the chosen version into the screen's own place, delete the other
   versions and the switcher, and search the tree for `EPF3-VARIANT`: no hit may remain. Only then
   is the change committed, through the usual lane. "None of them" deletes all of it.
