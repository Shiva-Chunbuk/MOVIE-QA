from typing import Any

import faiss
import numpy as np
from langchain_core.documents import Document
from langchain_core.retrievers import BaseRetriever

from .catalog import tokens


class MovieRetriever(BaseRetriever):
    """Search the catalog's normalized TF-IDF vectors by inner product."""

    catalog: Any
    index: Any

    @classmethod
    def from_catalog(cls, catalog):
        rows = [[v.get(term, 0) for term in catalog.idf] for v in catalog.vectors.values()]
        index = faiss.IndexFlatIP(len(catalog.idf))
        index.add(np.asarray(rows, dtype="float32"))
        return cls(catalog=catalog, index=index)

    def _get_relevant_documents(self, query: str) -> list[Document]:
        vector = self.catalog._vector(tokens(query))
        if not vector:
            return []
        row = [vector.get(term, 0) for term in self.catalog.idf]
        scores, indices = self.index.search(np.asarray([row], dtype="float32"), self.index.ntotal)
        results = []
        for score, position in zip(scores[0], indices[0]):
            if score <= 0:
                break
            movie = self.catalog.movies[position]
            results.append(Document(
                id=movie["id"], page_content=movie["overview"],
                metadata={"title": movie["title"], "source": movie["url"], "score": float(score)},
            ))
        return results
