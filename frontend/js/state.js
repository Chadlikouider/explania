/* Shared mutable UI state. Kept in one place so modules don't reach into each
 * other. Import the object and read/write its fields. */
export const state = {
  savedPapers: [],        // papers loaded from the DB
  libraryQuery: '',       // current "Search Library" filter text
  activeMode: 'keyword',  // find-papers search mode: keyword | semantic | research
  isSearching: false,
  currentPdfPaperId: null,
};
