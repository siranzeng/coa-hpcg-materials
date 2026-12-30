#include "../symgs-timing/symgs_observer.cpp"

#define WAVE_SYMGS_SYMBOL "_Z12ComputeSYMGSRK19SparseMatrix_STRUCTRK13Vector_STRUCTRS2_"

int OriginalWaveSYMGS(const SparseMatrix &, const Vector &, Vector &) asm("__real_" WAVE_SYMGS_SYMBOL);
int TimedWaveSYMGS(const SparseMatrix &, const Vector &, Vector &) asm("__wrap_" WAVE_SYMGS_SYMBOL);

int TimedWaveSYMGS(const SparseMatrix & a, const Vector & r, Vector & x) {
  if (inMeasuredCG) {
    for (Level & level : levels) {
      if (level.matrix == &a) {
        const double start = mytimer();
        const int result = OriginalWaveSYMGS(a, r, x);
        level.seconds += mytimer() - start;
        ++level.calls;
        return result;
      }
    }
    ++untrackedCalls;
  }
  return OriginalWaveSYMGS(a, r, x);
}
